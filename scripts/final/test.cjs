const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs');
const bank=require('../../dist/final/questions.json'), core=require('../../dist/final/core');
const root=path.resolve(__dirname,'../../dist/final');
assert.equal(new Set(core.makeQueue(bank.questions,'random')).size,177);
assert.equal(bank.questions.filter(q=>q.important).length,129);
for(const q of bank.questions){
 assert(q.question && q.answer && q.questionImages.length);
 for(const src of [...q.questionImages,...q.answerImages])assert(fs.existsSync(path.join(root,src)));
}
(async()=>{
 const b=await chromium.launch({channel:'msedge',headless:true});
 try {
 const p=await b.newPage({viewport:{width:1366,height:900}});
 p.setDefaultTimeout(4000);
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.goto(require('url').pathToFileURL(path.join(root,'index.html')).href);
 await p.click('[data-mode="ordered"]');
 await p.click('[data-chapter="7"]');
 assert.equal(await p.textContent('#question-id'),'QUESTION 7-1');
 await p.screenshot({path:path.join(root,'../../../dsa-final-preview.png')});
 await p.fill('#draft','思路'); await p.click('#favorite'); await p.click('#reveal');await p.click('#mark-review');
 await p.click('#next');assert(await p.isHidden('#answer-panel'));
 await p.reload();await p.click('[data-mode="review"]');assert.equal(await p.inputValue('#draft'),'思路');
 await p.click('[data-mode="ordered"]');await p.click('[data-chapter="13"]');
 await p.click('#reveal');assert((await p.textContent('#answer-content')).includes('37'));
 await p.setViewportSize({width:375,height:812});
 for(const c of bank.chapters){
 await p.click('[data-chapter="'+c.id+'"]');
 assert.equal(await p.textContent('#pool-count'),c.count+' 道可练习');
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 }
 assert.deepEqual(errors,[]);console.log('PASS');
 }finally{await b.close()}
})();
