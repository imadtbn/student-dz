document.addEventListener('DOMContentLoaded', async () => {
  const input=document.getElementById('searchPageInput');
  const results=document.getElementById('searchPageResults');
  const count=document.getElementById('searchPageCount');
  const status=document.getElementById('searchPageStatus');
  const filters=[...document.querySelectorAll('[data-page-filter]')];
  const pagination=document.getElementById('searchPagePagination');
  if(!input||!results)return;

  const normalize=value=>String(value||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[إأآا]/g,'ا').replace(/ى/g,'ي').replace(/ة/g,'ه').trim();
  const escapeHtml=value=>String(value||'').replace(/[&<>'"]/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[char]));
  const labels={tool:'أداة',procedure:'إجراء',faq:'سؤال شائع',university:'جامعة',school:'كلية / مدرسة',residence:'إقامة',platform:'خدمة'};
  const icons={'أداة':'fa-calculator','إجراء':'fa-list-check','سؤال شائع':'fa-circle-question','جامعة':'fa-building-columns','كلية / مدرسة':'fa-school','إقامة':'fa-building','خدمة':'fa-globe'};
  const requestedType=new URLSearchParams(location.search).get('type')||'all';
  const allowedTypes=['all','tool','university','school','residence','platform','procedure','faq'];
  let items=[],groups=[],activeType=allowedTypes.includes(requestedType)?requestedType:'all',page=1;
  const pageSize=12;
  try{
    const [ir,sr]=await Promise.all([fetch(CONFIG.getUrl('data/search/search-index.json')),fetch(CONFIG.getUrl('data/search/synonyms.json'))]);
    if(!ir.ok)throw new Error('تعذر تحميل فهرس البحث');
    const data=await ir.json();items=(data.items||[]).map(item=>({...item,displayType:labels[item.type]||item.type}));
    if(sr.ok){const synonymData=await sr.json();groups=synonymData.groups||[];}
  }catch(error){
    results.innerHTML='<div class="search-page-empty"><strong>تعذر تحميل نتائج البحث</strong>يرجى تحديث الصفحة بعد قليل.</div>';
    if(status)status.textContent=error.message;return;
  }

  const scoreItem=(item,terms,expanded,query)=>{
    const name=normalize(item.title),desc=normalize(item.description),keywords=normalize((item.keywords||[]).join(' '));
    let score=0,matched=0;
    for(const term of terms){
      let points=0;
      if(name===term)points=120;
      else if(name.includes(term))points=100;
      else if(keywords.includes(term))points=60;
      else if(desc.includes(term))points=20;
      else if([...expanded].some(alias=>alias!==term&&(name.includes(alias)||keywords.includes(alias)||desc.includes(alias))))points=45;
      if(points){score+=points;matched++;}
    }
    if(name===query)score+=30;
    score+=terms.length?Math.round(matched/terms.length*15):0;
    return {score,matched};
  };
  const iconFor=type=>icons[type]||'fa-magnifying-glass';
  const render=()=>{
    const query=normalize(input.value),terms=query.split(/\s+/).filter(Boolean),expanded=new Set(terms);
    groups.forEach(group=>{const aliases=group.map(normalize);if(aliases.some(alias=>terms.some(term=>alias.includes(term)||term.includes(alias))))aliases.forEach(alias=>expanded.add(alias));});
    let pool=activeType==='all'?items:items.filter(item=>item.type===activeType);
    let ranked=query.length<2?(activeType==='all'?[]:pool.map(item=>({item,score:0,matched:0}))):pool.map(item=>({item,...scoreItem(item,terms,expanded,query)})).filter(x=>x.score>0).sort((a,b)=>b.score-a.score||b.matched-a.matched||a.item.title.localeCompare(b.item.title,'ar'));
    const total=ranked.length,pages=Math.max(1,Math.ceil(total/pageSize));page=Math.min(page,pages);
    const visible=ranked.slice((page-1)*pageSize,page*pageSize);
    count.textContent=total+' نتيجة';
    status.textContent=query.length<2?'اكتب كلمتين على الأقل لبدء البحث، أو اختر تصنيفاً لتصفح محتواه.':(total?'نتائج البحث عن: '+input.value:'لا توجد نتائج مطابقة');
    results.innerHTML=visible.length?visible.map(({item})=>`<a class="search-page-result" href="${escapeHtml(CONFIG.getUrl(item.url))}"><span class="search-result-icon"><i class="fa-solid ${iconFor(item.displayType)}" aria-hidden="true"></i></span><span><strong>${escapeHtml(item.title)}</strong><small class="search-result-type">${escapeHtml(item.displayType)}</small><p>${escapeHtml(item.description||'')}</p></span></a>`).join(''):'<div class="search-page-empty"><strong>لم نعثر على نتائج مطابقة</strong>جرّب كلمة أقصر أو تصنيفاً مختلفاً، أو استخدم مرادفاً عربياً أو فرنسياً.</div>';
    pagination.innerHTML=pages>1?`<button type="button" data-page="${Math.max(1,page-1)}" ${page===1?'disabled':''}>السابق</button><span>صفحة ${page} من ${pages}</span><button type="button" data-page="${Math.min(pages,page+1)}" ${page===pages?'disabled':''}>التالي</button>`:'';
    filters.forEach(button=>{const active=button.dataset.pageFilter===activeType;button.setAttribute('aria-pressed',String(active));});
    const url=new URL(location.href);if(input.value.trim())url.searchParams.set('q',input.value.trim());else url.searchParams.delete('q');if(activeType!=='all')url.searchParams.set('type',activeType);else url.searchParams.delete('type');history.replaceState(null,'',url);
  };
  input.value=new URLSearchParams(location.search).get('q')||'';
  filters.forEach(button=>button.addEventListener('click',()=>{activeType=button.dataset.pageFilter;page=1;render();}));
  input.addEventListener('input',()=>{page=1;render();});
  pagination.addEventListener('click',event=>{const button=event.target.closest('[data-page]');if(button&&!button.disabled){page=Number(button.dataset.page);render();}});
  render();
});
