(() => {
  'use strict';
  const slides = [
    ['Latte','Bold Series','Coffee worth slowing down for.','Rich aromas, comforting flavours and a moment to yourself.','coffee'],
    ['Maharaja Burger','Burger Bar','Big flavours in every bite.','Find your favourite burger at the cafe.','burgers'],
    ['Margarita Pizza','Pizza','A slice of happiness.','Share a pizza and make a moment of it.','pizza'],
    ['Creamy Cheese Pasta','Pasta','Comfort on a plate.','An inviting bowl of creamy, cheesy goodness.','pasta'],
    ['Nutella Hazelnut Shake','Thick Shake','Sip something delicious.','Take a break with a thick, chocolatey shake.','shakes']
  ];
  const slug = name => name.trim().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'');
  const byId = id => document.getElementById(id);
  const pictures = [...document.querySelectorAll('.orbit-item')], tabs = [...document.querySelectorAll('[data-pick]')];
  let active = 0, items = [];
  tabs.forEach((tab,i)=>{
    const thumb = new Image();
    thumb.src = pictures[i].querySelector('img').src;
    thumb.alt = '';
    tab.prepend(thumb);
  });
  const toggle = byId('nav-toggle');
  function setNav(open){
    toggle.setAttribute('aria-expanded',String(open));
    byId('site-links').classList.toggle('expanded',open);
  }
  toggle.onclick=()=>setNav(toggle.getAttribute('aria-expanded')!=='true');
  document.addEventListener('click',e=>{ if(!toggle.contains(e.target))setNav(false); });
  document.addEventListener('keydown',e=>{if(e.key==='Escape' && toggle.getAttribute('aria-expanded')==='true'){setNav(false);toggle.focus();}});

  const select = index => {
    active = (index + slides.length) % slides.length;
    const mobile = window.matchMedia('(max-width:650px)').matches;
    const sceneWidth = byId('hero-visual').clientWidth;
    pictures.forEach((pic, i) => {
      const distance = ((i-active+2+slides.length)%slides.length)-2;
      const angle = distance*2*Math.PI/slides.length;
      const x = Math.sin(angle)*Math.min(sceneWidth*.40,220);
      const z = (Math.cos(angle)-1)*(mobile?140:255);
      pic.style.transform = `translate3d(calc(-50% + ${x}px),-50%,${z}px) rotateY(${-distance*18}deg)`;
      pic.style.opacity = distance===0?'1':'0';
      pic.style.filter = distance===0?'none':'brightness(.65)';
      pic.classList.toggle('is-active', distance===0);
      pic.setAttribute('aria-hidden',distance!==0);
    });
    const [name,cat,title,desc,word] = slides[active];
    byId('hero-name').textContent=name; byId('hero-title').textContent=title; byId('hero-desc').textContent=desc;
    const item=items.find(i=>i.name===name);
    byId('hero-price').textContent=item?'₹'+item.price:'';
    byId('hero-category').textContent='Explore '+word;
    byId('hero-category').href='menu.html?category='+encodeURIComponent(cat);
    byId('hero-add').href='menu.html?add='+slug(name);
    tabs.forEach((tab,i)=>tab.setAttribute('aria-pressed',i===active));
  };
  byId('prev').addEventListener('click',()=>select(active-1)); byId('next').addEventListener('click',()=>select(active+1));
  tabs.forEach((tab,i)=>tab.addEventListener('click',()=>select(i)));
  const visual=byId('hero-visual');
  visual.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();select(active+(e.key==='ArrowRight'?1:-1));}});
  let down=null;
  visual.addEventListener('pointerdown',e=>{if(e.target.closest('button,a'))return;down={x:e.clientX,y:e.clientY};visual.setPointerCapture(e.pointerId);});
  visual.addEventListener('pointerup',e=>{if(down&&Math.abs(e.clientX-down.x)>45&&Math.abs(e.clientX-down.x)>Math.abs(e.clientY-down.y))select(active+(e.clientX<down.x?1:-1));down=null;});
  visual.addEventListener('pointercancel',()=>down=null);
  window.addEventListener('resize',()=>select(active));
  select(0);
  // Read the original menu catalog, rather than maintaining duplicate items or prices.
  fetch('menu.html').then(r=>{if(!r.ok)throw Error('Menu unavailable');return r.text();}).then(html=>{
    items=JSON.parse(html.match(/var ITEMS = (\[.*?\]);/s)[1]);
    const cats=JSON.parse(html.match(/var CATS = (\[.*?\]);/s)[1]);
    const photoMap=Object.fromEntries([...html.matchAll(/"([^"\n]+)"\s*:\s*"(Photos\/dishes\/[^"\n]+)"/g)].map(m=>[m[1],m[2]]));
    const photo=(item)=>{const img=document.createElement('img'); img.src=photoMap[item.name]||'Photos/dishes/'+slug(item.name)+'.webp';img.alt=item.name;img.loading='lazy';img.onerror=()=>img.remove();return img;};
    byId('category-list').replaceChildren(...cats.map(cat=>{
      const a=document.createElement('a');a.className='category-tile';a.href='menu.html?category='+encodeURIComponent(cat);const item=items.find(i=>i.cat===cat&&photoMap[i.name])||items.find(i=>i.cat===cat);if(item)a.append(photo(item));const t=document.createElement('span');t.textContent=cat;a.append(t);return a;
    }));
    byId('bestseller-list').replaceChildren(...items.filter(i=>i.best).map(item=>{
      const c=document.createElement('article');c.className='food-pick';c.append(photo(item));
      const h=document.createElement('h3');h.textContent=item.name;c.append(h);
      const p=document.createElement('p');p.textContent='₹'+item.price+' · '+(item.veg?'Veg':'Non-veg');c.append(p);
      const a=document.createElement('a');a.className='button brown';a.textContent='Add to cart';a.href='menu.html?add='+slug(item.name);c.append(a);return c;
    }));
    select(active);
  }).catch(()=>{ /* Menu links remain available if the catalog fetch fails. */ });
  try{const stored=JSON.parse(sessionStorage.getItem('ghritam-cart-v7')||'{}'); byId('home-cart-count').textContent=Object.values(stored).reduce((n,c)=>n+(Number.isInteger(c.qty)?c.qty:0),0);}catch{}
  function status(){const parts=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date());const hour=Number(parts.find(p=>p.type==='hour').value),min=Number(parts.find(p=>p.type==='minute').value);byId('home-status').textContent=(hour*60+min>=630&&hour*60+min<1410)?'Open now':'Currently closed';}
  status();setInterval(status,60000);
})();

// Keep arrow controls next to the photo on touch layouts.
{
  const breakpoint = matchMedia('(max-width:760px)');
  const arrows = document.querySelector('.orbit-arrows');
  const place = () => document.querySelector(breakpoint.matches ? '.hero-visual' : '.orbit-tabs').append(arrows);
  place();
  breakpoint.addEventListener('change',place);
}
