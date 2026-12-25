(function(){
'use strict';
var root=document.documentElement;root.classList.add('js');
var $=function(id){return document.getElementById(id)};
window.dobroInit=function(){
  // контакти
  var C=window.DOBRO_CONTACTS||{},make={
    phone:function(v){return['tel:'+v.replace(/[^\d+]/g,''),v]},
    instagram:function(v){return['https://www.instagram.com/'+encodeURIComponent(v)+'/','@'+v]},
    telegram:function(v){return['https://t.me/'+encodeURIComponent(v),'@'+v]},
    email:function(v){return['mailto:'+v,v]}};
  document.querySelectorAll('[data-contact]').forEach(function(el){
    var k=el.dataset.contact,v=String(C[k]||'').trim().replace(/^@/,'');if(!v)return;
    var m=make[k](v),a=document.createElement('a');a.href=m[0];a.textContent=m[1];
    if(k==='instagram'||k==='telegram'){a.target='_blank';a.rel='noopener'}
    el.textContent='';el.appendChild(a);
  });
  // меню
  var bg=$('burger'),nav=$('nav');
  function menu(o){nav.classList.toggle('open',o);bg.setAttribute('aria-expanded',o)}
  if(bg){bg.onclick=function(){menu(!nav.classList.contains('open'))};nav.onclick=function(){menu(false)}}
  // лічильник днів
  var days=$('days');
  if(days){
    var n=new Date(),left=Math.round((Date.UTC(2027,7,24)-Date.UTC(n.getFullYear(),n.getMonth(),n.getDate()))/864e5),note=$('daysnote');
    if(left>0){
      var uk=root.lang!=='en',w=uk?(left%10===1&&left%100!==11?'день':left%10>1&&left%10<5&&(left%100<12||left%100>14)?'дні':'днів'):(left===1?'day':'days');
      days.previousElementSibling.textContent=note.dataset.date;
      days.textContent=left;days.className='num';note.textContent=w+' '+note.dataset.till;
    }
  }
  // розклад
  var week=$('week');
  document.querySelectorAll('.flt button').forEach(function(b){b.onclick=function(){
    document.querySelectorAll('.flt button').forEach(function(x){x.setAttribute('aria-pressed',x===b)});
    week.querySelectorAll('li').forEach(function(li){li.classList.toggle('off',b.dataset.f!=='all'&&li.dataset.k.split(' ').indexOf(b.dataset.f)<0)});
  }});
  // галерея
  var tr=$('track');
  if(tr){
    var go=function(d){var f=tr.querySelector('figure').getBoundingClientRect().width+14,calm=window.matchMedia&&matchMedia('(prefers-reduced-motion:reduce)').matches;tr.scrollBy({left:d*f,behavior:calm?'auto':'smooth'})};
    $('prev').onclick=function(){go(-1)};$('next').onclick=function(){go(1)};
    tr.onkeydown=function(e){if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();go(e.key==='ArrowRight'?1:-1)}};
  }
  tour();
  form();
};
// 3D-модель клубу: вікно відкривається одразу, модель вантажиться лише після натискання
function tour(){
  var d=$('t3');if(!d)return;
  var hist=false,y=0,preview=root.hasAttribute('data-preview');
  function close(){if(d.close)d.close();else{d.removeAttribute('open');d.dispatchEvent(new Event('close'))}}
  // після закриття людина лишається там, де була, навіть якщо в адресі є #club
  function stay(){window.scrollTo({top:y,behavior:'instant'})}
  function home(){window.removeEventListener('popstate',home);history.scrollRestoration='auto';stay();requestAnimationFrame(stay)}
  function back(){if(d.open||d.hasAttribute('open')){hist=false;close();home()}}
  d.addEventListener('close',function(){root.classList.remove('lock');window.removeEventListener('popstate',back);if(hist){hist=false;window.addEventListener('popstate',home);history.back()}});
  $('t3-x').onclick=close;
  function open(view){
    y=window.scrollY;
    if(d.showModal)d.showModal();else d.setAttribute('open','');
    root.classList.add('lock');
    // кнопка «Назад» на телефоні закриває модель, а не сайт
    if(!preview)try{history.scrollRestoration='manual';history.pushState({t3:1},'');hist=true;window.addEventListener('popstate',back)}catch(e){hist=false}
    import('./3d/club.js'+(d.dataset.v||'')).then(function(m){return m.start(d,view)}).catch(function(e){console.error(e);$('t3-lt').textContent=JSON.parse(d.dataset.t).fail;$('t3-lb').hidden=true});
  }
  document.querySelectorAll('[data-t3]').forEach(function(b){b.onclick=function(){var v=b.dataset.t3;open(+v||v)}});
}
function form(){
  var f=$('form');if(!f)return;
  var M=JSON.parse(f.dataset.msgs),t0=Date.now(),preview=root.hasAttribute('data-preview'),busy=false;
  var status=$('status'),send=$('send'),done=$('done');
  $('pv').hidden=!preview;
  function who(){
    var c=$('who-child').checked,k=c?'child':'self';f.classList.toggle('child',c);
    $('whohint').textContent=$('whohint').dataset[k];$('consent-t').textContent=$('consent-t').dataset[k];
    if(!c){$('age').value='';err('age','')}
  }
  // згода стосується конкретного тексту: змінився текст, галочку ставлять знову
  $('who-self').onchange=$('who-child').onchange=function(){$('consent').checked=false;who()};
  document.querySelectorAll('[data-who]').forEach(function(a){a.addEventListener('click',function(){$('who-child').checked=true;$('consent').checked=false;who()})});
  function err(k,m){var i=$(k),e=$('e-'+k);if(!i||!e)return;e.textContent=m||'';m?i.setAttribute('aria-invalid','true'):i.removeAttribute('aria-invalid')}
  function phoneOk(v){
    var plus=/^\s*(\+|00)/.test(v),d=v.replace(/\D/g,'');if(/^00/.test(d))d=d.slice(2);
    if(/[^\d\s()+\-.]/.test(v)||/^0*$/.test(d))return false;
    if(/^380/.test(d))return d.length===12;if(!plus)return/^0[1-9]\d{8}$/.test(d);return d.length>=8&&d.length<=15&&d[0]!=='0';
  }
  function check(){
    var b=[];
    function t(k,ok){err(k,ok?'':M[k]);if(!ok)b.push(k)}
    t('name',$('name').value.trim().length>1);t('phone',phoneOk($('phone').value));
    var m=$('email').value.trim();t('email',!m||/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(m));
    t('age',!$('who-child').checked||!!$('age').value);t('msg',$('msg').value.length<=600);t('consent',$('consent').checked);
    return b;
  }
  ['name','phone','email','age','msg','consent'].forEach(function(k){$(k).addEventListener('input',function(){if($(k).getAttribute('aria-invalid'))err(k,'')})});
  function show(h,p){$('done-h').textContent=h;$('done-p').textContent=p;f.hidden=true;done.hidden=false;done.focus()}
  function fail(m){status.textContent=m;busy=false;send.disabled=false;send.textContent=send.dataset.idle}
  $('again').onclick=function(){f.reset();who();t0=Date.now();done.hidden=true;f.hidden=false;fail('');$('name').focus()};
  f.onsubmit=function(ev){
    ev.preventDefault();if(busy)return;
    var bad=check();if(bad.length){status.textContent=M.fields;$(bad[0]).focus();return}
    status.textContent='';
    if(preview){show(M.pv_h,M.pv);return}
    busy=true;send.disabled=true;send.textContent=send.dataset.busy;$('elapsed').value=Date.now()-t0;
    var ctl=window.AbortController?new AbortController():null,tm=setTimeout(function(){ctl&&ctl.abort()},40000);
    fetch(f.action,{method:'POST',body:new FormData(f),headers:{Accept:'application/json'},signal:ctl?ctl.signal:undefined}).then(function(r){
      return r.json().catch(function(){return{}}).then(function(j){
        clearTimeout(tm);
        if(r.ok&&j.ok){f.reset();who();fail('');show(M.ok_h,M.ok);return}
        if(r.status===422&&j.errors){j.errors.forEach(function(k){err(k,M[k])});fail(M.fields);var x=$(j.errors[0]);x&&x.focus();return}
        fail(r.status===429?M.many:r.status===503?M.off:M.fail);
      });
    }).catch(function(){clearTimeout(tm);fail(M.net)});
  };
  who();
}
window.dobroInit();
})();
