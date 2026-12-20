const {chromium}=require('playwright'),assert=require('node:assert')
;(async()=>{
let b=await chromium.launch({channel:'chrome',headless:true})
try{
const p=await b.newPage({viewport:{width:1150,height:710}}),errors=[]
p.setDefaultTimeout(5000);p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)})
const html=require('fs').readFileSync('home-panel/index.html','utf8')
let n=0,net=[]
const rows=Array.from({length:139},(_,i)=>({id:'sensor.t'+i,name:'Sample very long room temperature '+i,kind:'temperature',state:'21',unit:'°C',area:'Bedroom '+Math.floor(i/2)}))
await p.route('**/*',route=>{
const r=route.request(),path=new URL(r.url()).pathname
if(path==='/')return route.fulfill({contentType:'text/html',body:html})
if(path==='/catalog')return route.fulfill({json:{rows:Array.from({length:1200},(_,i)=>({...rows[0],selected:false,id:'sensor.test'+i,name:'Test '+i}))}})
if(path==='/dashboard'){rows[0].state=String(++n);return route.fulfill({json:{rows,discovery:true,live:true,revision:n}})}
if(path!='/changes')net.push(path)
return route.fulfill({json:{}})
})
const at=s=>p.locator(s),click=s=>at(s).click(),press=t=>p.getByText(t,{exact:true}).filter({visible:true}).first().click(),settings=async t=>{await click('#settings');await press(t)},wait=ms=>p.waitForTimeout(ms)
await p.goto('http://panel.test/')
await p.setViewportSize({width:375,height:720})
await press('Continue');await press('Yes, compare options')
const method=at('#options select')
await method.selectOption('local');assert((await at('#options').innerText()).includes('ollama_url'))
await method.selectOption('cloud');assert((await at('#options').innerText()).includes('API credits'))
assert(await p.evaluate(()=>document.querySelector('#options').scrollWidth<=document.querySelector('#options').clientWidth+1))
await method.selectOption('prompt');await press('Continue');await at('input[value=free]').check();await press('Use layout')
await press('No, keep off');await press('Review devices');await at('#save').waitFor();await click('#save');await press('Keep current layout');assert.equal(await p.evaluate(()=>board.mode),'free');await p.setViewportSize({width:1150,height:710});await wait(300)
await at('main article').first().waitFor()

p.on('dialog',async d=>{console.log('dialog',d.message());await d.accept()})
assert.equal(await p.evaluate(()=>board.mode),'fine');assert.deepEqual(net,[])
await settings('Setup');await press('Continue');await press('Continue without AI');await at('input[value=fixed]').check();await press('Skip setup')
assert.equal(await p.evaluate(()=>board.mode),'fine')
await p.evaluate(()=>applyLayout(JSON.parse(JSON.stringify(fullExport()))))
await click('#discover');await press('Show more');assert.equal(await at('dialog[open] label input[type=checkbox]').count()>=240,true);await click('#close')
await settings('External AI')
const prompt=await at('#options textarea').nth(1).inputValue(),ref=prompt.match(/"ref":"([^"]+)"/)[1]
assert(!/sensor\.|Bedroom|Sample very/.test(prompt))
const test=async ids=>{await at('#options textarea').last().fill(JSON.stringify({ref,tiles:[{ids,name:'New tile',icon:'home',size:'wide'}],hide:['e3']}));await press('Preview')}
await test(['e1','e1']);await press('Unknown or repeated ID.')
await test(['e1','e2']);assert(!await at('#options .planRow input').last().isChecked())
await press('Back up & apply')
await at('main').getByText('New tile',{exact:true}).first().waitFor()
await settings('Restore layout')
assert(!(await at('main').innerText()).includes('New tile'))
await settings('Manual group');await at('.picker input').first().check();await at('.picker input').nth(1).check();await press('Back up & apply')
await click('#settings')
const sel=at('#morePrefs select').first()
assert.equal(await sel.locator('option').count(),41)
for(let l of ['ar','he','de','en']){await sel.selectOption(l);assert.equal(await at('html').getAttribute('dir'),['ar','he'].includes(l)?'rtl':'ltr')}
await press('Dashboards');await at('[placeholder="New profile"]').fill('Test');await press('Create profile')
await wait(900);assert(await p.evaluate(()=>localStorage.hpCommunityActive?.startsWith('p')))
await p.evaluate(()=>keep('language','de'));await p.reload();assert.equal(await at('html').getAttribute('lang'),'de')
assert.deepEqual(errors,[]);assert.deepEqual(net,[])
await at('#options select').selectOption('de');await press('Weiter');await press('Ohne KI weiter');await press('Layout übernehmen');await press('Nein, deaktiviert lassen');await press('Layout behalten');await p.reload();assert.equal(await at('#options').isVisible(),false);assert.deepEqual(errors,[]);console.log('PASS 2.1')
}finally{await b.close()}
})()
