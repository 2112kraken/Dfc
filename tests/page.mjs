// Проверка страниц: node tests/page.mjs (сначала npm i jsdom)
import {JSDOM,VirtualConsole} from 'jsdom';import fs from 'fs';import path from 'path';
let bad=0;const T=(n,c)=>{console.log(c?'OK  ':'FAIL',n);if(!c)bad++};
const load=async(root,page,fetchImpl)=>{const errs=[];const vc=new VirtualConsole();vc.on('jsdomError',e=>{if(!/Not implemented/.test(e.message))errs.push(e.message)});
 const d=await JSDOM.fromFile(path.join(root,page),{runScripts:'dangerously',resources:'usable',pretendToBeVisual:true,virtualConsole:vc,beforeParse(w){w.fetch=fetchImpl;w.scrollTo=()=>{};w.Element.prototype.scrollIntoView=function(){w.__sc=this.id};w.Element.prototype.scrollBy=function(o){w.__by=o.left}}});
 await new Promise(r=>d.window.addEventListener('load',r));d.errs=errs;return d};
const S=path.join(import.meta.dirname,'..','site');const tick=()=>new Promise(r=>setTimeout(r,30));
for(const [pg,lg] of [['index.html','uk'],['en/index.html','en']]){
 let calls=[],next={status:200,body:{ok:true}};
 const d=await load(S,pg,async(u,o)=>{calls.push([String(u),o]);if(next==='net')throw new Error('x');return{ok:next.status<300,status:next.status,json:async()=>next.body}});
 const w=d.window,D=w.document,$=i=>D.getElementById(i);
 T(lg+' no script errors',d.errs.length===0);if(d.errs.length)console.log(d.errs);
 T(lg+' countdown '+$('days').textContent+' '+$('daysnote').textContent,+$('days').textContent>200);
 T(lg+' preview note hidden',$('pv').hidden);T(lg+' consent unticked',!$('consent').checked);
 const sub=()=>$('form').dispatchEvent(new w.Event('submit',{cancelable:true,bubbles:true}));
 sub();T(lg+' empty form blocked',calls.length===0&&$('e-name').textContent&&$('e-phone').textContent&&$('e-consent').textContent&&!$('e-email').textContent&&$('status').textContent);
 $('name').value='Тест';$('name').dispatchEvent(new w.Event('input'));T(lg+' error clears',!$('e-name').textContent);
 $('phone').value='000 000 00 00';$('consent').checked=true;sub();T(lg+' bad phone',!!$('e-phone').textContent&&calls.length===0);
 D.querySelector('[data-who=child]').click();T(lg+' kids button switches form',$('who-child').checked&&$('form').classList.contains('child')&&!$('consent').checked&&/опікун|guardian/.test($('consent-t').textContent));
 $('phone').value='067 123 45 67';$('consent').checked=true;sub();T(lg+' child needs age',!!$('e-age').textContent&&calls.length===0);
 $('age').value='7-9';next={status:422,body:{ok:false,errors:['phone']}};sub();await tick();T(lg+' server field error',!!$('e-phone').textContent&&!$('send').disabled);
 next={status:429,body:{}};sub();await tick();T(lg+' too many: '+$('status').textContent,/година|годину|hour/.test($('status').textContent));
 next={status:502,body:{}};sub();await tick();T(lg+' fail keeps data',$('name').value==='Тест'&&$('status').textContent.length>10);
 next='net';sub();await tick();T(lg+' offline',/інтернет|internet/.test($('status').textContent));
 next={status:200,body:{ok:true}};sub();sub();const c0=calls.length;await tick();T(lg+' success, no double send',calls.length===c0&&!$('done').hidden&&$('form').hidden&&/списку|list/.test($('done-h').textContent));
 const fd=calls.at(-1)[1].body;T(lg+' posts to handler',/\/api\/signup\.php$/.test(calls.at(-1)[0])&&fd.get('who')==='child'&&fd.get('lang')===lg&&+fd.get('elapsed')>=0);
 $('again').click();T(lg+' again resets',!$('form').hidden&&$('name').value===''&&!$('form').classList.contains('child'));
 $('flt-kids').click();const off=[...D.querySelectorAll('#week li')].map(l=>l.classList.contains('off'));T(lg+' schedule filter',off.filter(x=>!x).length===3&&off.length===11);
 $('burger').click();T(lg+' menu',$('nav').classList.contains('open')&&$('burger').getAttribute('aria-expanded')==='true');
 T(lg+' placeholders are not links',['phone','instagram','telegram'].every(k=>!D.querySelector(`[data-contact=${k}] a`)));
 w.DOBRO_CONTACTS.telegram='@dobro_win';w.DOBRO_CONTACTS.phone='+380 67 1';w.dobroInit();T(lg+' real contacts become links',D.querySelector('[data-contact=telegram] a').href==='https://t.me/dobro_win'&&D.querySelector('[data-contact=phone] a').href==='tel:+380671');
 const dl=$('t3'),X=JSON.parse(dl.dataset.t);dl.showModal=()=>dl.setAttribute('open','');dl.close=()=>{dl.removeAttribute('open');dl.dispatchEvent(new w.Event('close'))};
 T(lg+' 3D closed at start',!dl.hasAttribute('open')&&!D.documentElement.classList.contains('lock'));
 $('open3d').click();await tick();T(lg+' 3D opens, page locked',dl.hasAttribute('open')&&D.documentElement.classList.contains('lock'));
 T(lg+' 3D failure is explained',$('t3-lt').textContent===X.fail&&$('t3-lb').hidden); // jsdom не умеет модули: проверяем отказ
 $('t3-x').click();await tick();T(lg+' 3D closes',!dl.hasAttribute('open')&&!D.documentElement.classList.contains('lock'));
 D.querySelector('[data-t3="6"]').click();await tick();w.dispatchEvent(new w.PopStateEvent('popstate'));T(lg+' phone Back closes 3D',!dl.hasAttribute('open'));
 T(lg+' 10 rooms, all pictures lead to 3D',X.rooms.length===10&&[...D.querySelectorAll('.track figure')].every(f=>f.querySelector('[data-t3]')));
 T(lg+' 3D files exist',['club.bin','club.js','light-inside.webp','LICENSES.txt'].every(f=>fs.existsSync(path.join(S,'assets/3d',f)))&&fs.existsSync(path.join(S,path.dirname(pg),dl.dataset.src.split('?')[0])));
 const ids=[...D.querySelectorAll('[id]')].map(x=>x.id);T(lg+' unique ids',new Set(ids).size===ids.length);
 const broken=[...D.querySelectorAll('a[href^="#"]')].filter(a=>!$(a.getAttribute('href').slice(1)));T(lg+' anchors resolve',!broken.length);
 const files=[...D.querySelectorAll('img,link[rel~=icon],link[rel=stylesheet],link[rel=preload],script[src],a[href$=".html"]')].flatMap(x=>[(x.getAttribute('src')||x.getAttribute('href')),...(x.getAttribute('srcset')||'').split(',').map(s=>s.trim().split(' ')[0])]).filter(x=>x&&!/^http/.test(x)).map(f=>path.join(S,path.dirname(pg),f.split('?')[0])).filter(f=>!fs.existsSync(f));T(lg+' files exist',!files.length);if(files.length)console.log(files);
 T(lg+' inputs labelled',[...D.querySelectorAll('input:not([type=hidden]),select,textarea')].every(i=>i.labels.length));w.close();
}
console.log('ошибок:',bad);process.exit(bad?1:0)
