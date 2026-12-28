"""Extract source-backed question/answer pairs; images preserve PDF mathematics."""
import re, json
from pathlib import Path
from collections import Counter
import pymupdf as fitz
from PIL import Image, ImageChops, ImageOps

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'dist/final'
ASSETS=OUT/'assets/questions'
ASSETS.mkdir(parents=True,exist_ok=True)
doc=fitz.open(OUT/'source.pdf')
lines=[]
for pi,p in enumerate(doc):
    if pi==66: p.set_mediabox(fitz.Rect(0,0,530,p.rect.height))
    for b in p.get_text('dict')['blocks']:
        for l in b.get('lines',[]):
            text=''.join(s['text'] for s in l['spans'])
            if text.strip() and l['bbox'][1]<650:
                lines.append(dict(page=pi, text=text, bbox=l['bbox'], baseline=l['spans'][0]['origin'][1]))
CHAPTERS='图 内排序 文件管理和外排序 检索 索引技术 高级数据结构'.split()
TYPES=['填空题','选择题','辨析与简答','算法设计与分析','证明题']
head_re=re.compile(r'^[一二三四五]、')
q_re=re.compile(r'^([789]|1[012])-([0-9]+)\.')
answer_re=re.compile(r'^(答[：:]|证明（举反例）[.]|证明[.．]|\(1\) 证明[.．])')
pages={}
SCALE=2.7
def raster(pi):
    if pi not in pages:
        if len(pages)>3: pages.pop(next(iter(pages)))
        p=doc[pi].get_pixmap(matrix=fitz.Matrix(SCALE,SCALE),alpha=False)
        pages[pi]=Image.frombytes('RGB',[p.width,p.height],p.samples)
    return pages[pi]

def boundary(line):
    # Find a white scan line near the leading text baseline. Font metric boxes
    # overlap for radicals/superscripts, so their bbox tops are not valid cuts.
    im=raster(line['page']).convert('L')
    target=line['baseline']-11.5
    candidates=[]
    for py in range(round((target-2.5)*SCALE),round((target+1.5)*SCALE)):
        row=im.crop((round(51*SCALE),py,round(454*SCALE),py+1))
        dark=sum(1 for v in row.tobytes() if v<190)
        candidates.append((dark,abs(py-target*SCALE),py))
    return (min(candidates)[2]+int(line["text"].startswith("12-2.")))/SCALE

def loc(line): return (line['page'],boundary(line))
def chunks(start,end,key):
    images=[];texts=[];regions=[]
    for pi in range(start[0],end[0]+1):
        top=start[1] if pi==start[0] else 56
        bottom=end[1] if pi==end[0] else 650
        if bottom-top<1: continue
        right={34:467,41:495,44:495,53:480,66:527}.get(pi,454)
        region=(51,top,right,bottom)
        im=raster(pi).crop(tuple(round(v*SCALE) for v in region))
        diff=ImageChops.difference(im,Image.new('RGB',im.size,'white')).convert('L').point(lambda v:255 if v>65 else 0)
        box=diff.getbbox()
        if box is None: continue
        # Preserve a consistent horizontal scale; trim only blank vertical margins.
        y0=max(0,box[1]-4);y1=min(im.height,box[3]+5)
        im=im.crop((0,y0,im.width,y1))
        name=f'{key}-{len(images)+1}.webp'
        if key not in {'mock-1-a','mock-2-a','mock-3-a','mock-5-a','mock-6-a'}:
            im.save(ASSETS/name,format='WEBP',lossless=True)
        images.append('assets/questions/'+name)
        actual=(51,top+y0/SCALE,right,top+y1/SCALE)
        regions.append({'page':pi+1,'rect':[round(v,3) for v in actual]})
        texts.append('\n'.join(l['text'] for l in lines if l['page']==pi and top<=l['baseline']<bottom))
    return images,'\n'.join(texts),regions


bank=[]
TYPES.insert(3,'算法填空')
def add(c,n,t,q,end,a,stop):
    key=f'{c}-{n}' if c!=13 else f'mock-{n}'
    qi,qt,qr=chunks(loc(q),end,key+'-q')
    ai,at,ar=chunks(loc(a),stop,key+'-a')
    assert qi and ai and qt and at,key
    bank.append(dict(id=key,chapter=c,chapterName=(CHAPTERS+['模拟卷'])[c-7],
        type=t,number=n,important='★' in q['text'],question=qt,answer=at,
        questionImages=qi,answerImages=ai,questionRegions=qr,answerRegions=ar,
        sourcePage=q['page']+1,printedPage=q['page']-3,source='模拟卷' if c==13 else '分章题'))

def main():
    body=[l for l in lines if 8<=l['page']<100]
    marks=[i for i,l in enumerate(body) if q_re.match(l['text'])]
    assert len(marks)==160
    for i,j in zip(marks,marks[1:]+[len(body)]):
        q=body[i]
        c,n=map(int,q_re.match(q['text']).groups())
        h=next(l['text'][0] for l in reversed(body[:i]) if head_re.match(l['text']))
        t=TYPES['一二三 四五'.index(h)]
        if h=='四' and '算法填空' in q['text']:t='算法填空'
        a,=[l for l in body[i+1:j] if answer_re.match(l['text'])]
        stop=next((loc(l) for l in body[i+1:j] if head_re.match(l['text']) or re.match(r'^第\d+ 章',l['text'])),None)
        add(c,n,t,q,loc(a),a,stop or (loc(body[j]) if j<len(body) else (99,650)))
    mock=[l for l in lines if 100<=l['page']<106]
    heads=[i for i,l in enumerate(mock) if head_re.match(l['text'])]
    for sec,(i,j) in enumerate(zip(heads,heads[1:]+[len(mock)])):
        block=mock[i+1:j]
        stop=loc(mock[j]) if j<len(mock) else (105,650)
        qs=[l for l in block if re.match(r'^\d+\.',l['text']) and l['bbox'][0]<70] if sec!=2 else block[:1]
        assert len(qs)==[8,4,1,2,2][sec]
        if sec<2:
            start=next(l for l in block if l['text'].startswith('答：'))
            answers=[l for l in block[block.index(start):] if re.match(r'^\d+\.',l['text'])]
            if sec==1:answers.insert(0,start)
        else:answers=[l for l in block if answer_re.match(l['text'])]
        assert len(answers)==len(qs)
        for k,(q,a) in enumerate(zip(qs,answers)):
            end=loc(qs[k+1] if k+1<len(qs) else start) if sec<2 else loc(a)
            after=loc((answers if sec<2 else qs)[k+1]) if k+1<len(qs) else stop
            add(13,len(bank)-159,TYPES[[int(k==7),2,3,4,5][sec]],q,end,a,after)
    # The first few answers have interleaved subscripts across adjacent lines.
    for n,text in {
        1:'37（9 × 8 / 2 + 1 = 36 + 1）。',
        2:'⌈logₖ m⌉；4 趟（256 → 64 → 16 → 4 → 1）。',
        3:'最少 1 个，最多 300 个（⌈3000 / 10⌉）。',
        5:'成功时 ½ × (1 + 1 / (1 − 0.5)) = 1.5；失败时 ½ × (1 + 1 / (1 − 0.5)²) = 2.5。',
        6:'1 到 2 个（子结点数为 ⌈3 / 2⌉ = 2 到 3）。'
    }.items():
        bank[159+n].update(answer=text,answerImages=[])
    contexts={}
    for c,pi in [(7,8),(8,24)]:
        group=[l for l in body if l['page']==pi]
        imgs,txt,regs=chunks(loc(group[1]),loc(next(l for l in group if head_re.match(l['text']))),f'context-{c}')
        contexts[c]=dict(images=imgs,text=txt,regions=regs)
    chapters=[]
    for c,name in enumerate(CHAPTERS+['模拟卷'],7):
        nums=[q['number'] for q in bank if q['chapter']==c]
        assert nums==list(range(1,len(nums)+1))
        chapters.append(dict(id=c,name=name,count=len(nums)))
    payload=dict(title='数算 A · 期末复习题库',sourceFile='期末复习题库.pdf',total=len(bank),chapters=chapters,types=TYPES,questions=bank,contexts=contexts)
    (OUT/'questions.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf8')
    (OUT/'questions.js').write_text('window.QUESTION_BANK = '+json.dumps(payload,ensure_ascii=False)+';\n',encoding='utf8')

    print(chapters,Counter(q['type'] for q in bank))

if __name__=='__main__':main()
