// Unified live search with keyboard navigation and accessible listbox semantics.
document.addEventListener('DOMContentLoaded', async () => {
    const searchInput = document.getElementById('mainSearch');
    const searchResults = document.getElementById('searchResults');
    if (!searchInput || !searchResults) return;

    const tools = [
        ['القاموس العربي العربي','معاني الكلمات والجذور والمرادفات والأضداد','tools/arabic-dictionary.html','أداة'],
        ['حاسبة الميزانية','احسب مصاريفك الشهرية والسنوية','tools/budget-calculator.html','أداة'],
        ['حاسبة التغذية والوجبات الذكية','حساب السعرات الحرارية والماكروز وتوزيع الوجبات اليومية','tools/nutrition-calculator.html','أداة'],
        ['أدوات النصوص','عداد الكلمات وتنسيق النصوص للبحوث','tools/text-tools.html','أداة'],
        ['حاسبة المعدل','احسب معدل السداسي بدقة','tools/average-calculator.html','أداة'],
        ['الآلة الحاسبة الذكية','احسب المعادلات واحفظ النتائج والمعادلات في المتصفح مع إمكانية التعديل والحذف وإعادة الاستخدام','tools/calculator.html','أداة'],
        ['المعدل السنوي','احسب المعدل السنوي','tools/semester-calculator.html','أداة'],
        ['حساب النسبة','حساب النسبة المئوية','tools/percentage-calculator.html','أداة'],
        ['مؤقت بومودورو','نظم وقت دراستك','tools/pomodoro.html','أداة'],
        ['إنشاء CV','أنشئ سيرتك الذاتية','tools/cv-builder.html','أداة'],
        ['إنشاء QR Code','تحويل نص أو رابط إلى رمز استجابة سريعة','tools/qr-generator.html','أداة'],
        ['أدوات PDF','أدوات للتعامل مع ملفات PDF','tools/pdf-tools.html','أداة'],
        ['ضغط الصور','تصغير حجم الصور','tools/image-compressor.html','أداة'],
        ['الخريطة الجامعية','الجامعات والإقامات والمدارس على الخريطة','tools/maps.html','أداة'],
        ['محول الوحدات','تحويل الطول والوزن والحجم والحرارة والزمن','tools/unit-converter.html','أداة'],
        ['مولد جدول الدراسة','أنشئ جدولك الأسبوعي ونظم حصصك','tools/study-schedule.html','أداة'],
        ['حساب الأيام بين تاريخين','احسب المدة بالأيام والأسابيع','tools/date-difference.html','أداة'],
        ['حاسبة الترتيب والنقاط','احسب مجموع النقاط والمتوسط الموزون','tools/points-ranking.html','أداة'],
        ['البطاقات التعليمية والاختبارات','أنشئ بطاقات مراجعة واختبر معلوماتك','tools/flashcards.html','أداة'],
        ['مخطط الامتحانات والمهام الجامعية','نظم الامتحانات والفروض والبحوث ومواعيد التسجيل','tools/exam-planner.html','أداة'],
        ['بوصلة القبلة','حدد اتجاه القبلة والشمال من موقعك أو مدينتك','tools/qibla-compass.html','أداة'],
        ['سجل الملاحظات والمواعيد','دوّن ملاحظاتك ومهامك ومواعيدك','tools/notes-calendar.html','أداة'],
        ['مولد خطة البحث','أنشئ هيكل خطة البحث ومذكرة التخرج','tools/research-plan.html','أداة'],
        ['مولد مراجع APA','أنشئ مراجعك وفق أسلوب APA 7','tools/apa-generator.html','أداة'],
        ['الرزنامة الهجرية والميلادية','حوّل بين التاريخين الهجري والميلادي','tools/hijri-calendar.html','أداة'],
        ['عداد المواعيد الدراسية','أنشئ عداداً تنازلياً للامتحانات والتسجيلات','tools/countdown.html','أداة']
    ].map(([name,description,url,type])=>({name,description,url,type}));
    let index=[...tools];
    let unifiedIndexLoaded=false;
    let synonymGroups=[];
    try{
        const [indexResponse,synonymsResponse]=await Promise.all([fetch(CONFIG.getUrl('data/search/search-index.json')),fetch(CONFIG.getUrl('data/search/synonyms.json'))]);
        if(!indexResponse.ok)throw new Error('Search index HTTP '+indexResponse.status);
        const payload=await indexResponse.json();
        const labels={tool:'أداة',procedure:'إجراء',faq:'سؤال شائع',university:'جامعة',school:'كلية / مدرسة',residence:'إقامة',platform:'خدمة'};
        if(Array.isArray(payload.items)){index=payload.items.map(item=>({name:item.title,description:item.description||'',url:item.url,type:labels[item.type]||item.type,keywords:item.keywords||[]}));unifiedIndexLoaded=true;}
        if(synonymsResponse.ok){const synonymPayload=await synonymsResponse.json();synonymGroups=Array.isArray(synonymPayload.groups)?synonymPayload.groups:[];}
    }catch(error){console.warn('Unified search index unavailable; using legacy sources.',error);}

    const normalize=value=>String(value||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[إأآا]/g,'ا').replace(/ى/g,'ي').replace(/ة/g,'ه').trim();
    const addItems=(items,type,mapper)=>{if(!Array.isArray(items))return;items.forEach(item=>{const mapped=mapper(item);if(mapped&&mapped.name)index.push({...mapped,type});});};
    if(!unifiedIndexLoaded)try{
        const base=CONFIG.getUrl('data/');
        const [uR,rR,eR,pR]=await Promise.all([fetch(`${base}universities.json`),fetch(`${base}residences.json`),fetch(`${base}ecoles.json`),fetch(`${base}platforms.json`)]);
        const [universities,residences,ecoles,platforms]=await Promise.all([uR.ok?uR.json():null,rR.ok?rR.json():null,eR.ok?eR.json():null,pR.ok?pR.json():null]);
        addItems(universities?.universities,'جامعة',u=>({name:u.name,description:[u.wilaya,...(u.specialties||[]),u.description].filter(Boolean).join(' • '),url:u.officialUrl||'universities/index.html'}));
        addItems(residences?.residences,'إقامة',r=>({name:r.name,description:[r.wilaya,r.gender==='female'?'إناث':r.gender==='male'?'ذكور':''].filter(Boolean).join(' • '),url:'residences/index.html'}));
        addItems(ecoles,'كلية / مدرسة',e=>({name:e.name,description:[e.wilaya,...(e.specialties||[]),...(e.services||[])].filter(Boolean).join(' • '),url:e.officialUrl||'ecoles/index.html'}));
        addItems(platforms?.platforms,'خدمة',p=>({name:p.name,description:p.description,url:p.officialUrl||'platforms/index.html'}));
    }catch(error){console.warn('Unified search data loading failed:',error);}
    // Deduplicate by canonical destination and normalized title, keeping the richest record.
    const uniqueIndex=Array.from(new Map(index.map(item=>[normalize(item.url)+'|'+normalize(item.name),item])).values());
    const levenshtein=(a,b)=>{
        if(a===b)return 0;
        if(!a.length)return b.length;
        if(!b.length)return a.length;
        let previous=Array.from({length:b.length+1},(_,i)=>i);
        for(let i=1;i<=a.length;i++){
            const current=[i];
            for(let j=1;j<=b.length;j++)current[j]=Math.min(current[j-1]+1,previous[j]+1,previous[j-1]+(a[i-1]===b[j-1]?0:1));
            previous=current;
        }
        return previous[b.length];
    };
    const fuzzyTokenMatch=(term,token)=>{
        if(term.length<4||token.length<4)return false;
        const limit=term.length>=8?2:1;
        return levenshtein(term,token)<=limit;
    };
    const intentTerms={
        'أداة':['حاسبة','اداة','مولد','مؤقت','محول','بوصلة','عداد','calculator','tool','generator'],
        'جامعة':['جامعة','جامعه','universite','university'],
        'كلية / مدرسة':['مدرسة','معهد','كلية','ecole','school','institute'],
        'إقامة':['إقامة','سكن','إيواء','residence','logement'],
        'خدمة':['منصة','خدمة','platform','service'],
        'إجراء':['خطوات','إجراء','طريقة','كيفية','procedure','demarche'],
        'سؤال شائع':['كيف','ما هي','هل','سؤال','faq']
    };
    const fieldWeights={name:100,title:100,keywords:60,synonym:45,type:35,description:20};
    const scoreItem=(item,terms,expandedTerms,query,intent)=>{
        const name=normalize(item.name||item.title);
        const description=normalize(item.description);
        const keywords=normalize((item.keywords||[]).join(' '));
        const type=normalize(item.type);
        const fields={name,keywords,description,type};
        let score=0,matched=0;
        terms.forEach(term=>{
            let best=0;
            if(name===term||name.includes(term))best=fieldWeights.name;
            else if(keywords.split(/\s+/).some(token=>token===term||token.includes(term)))best=fieldWeights.keywords;
            else if(description.includes(term))best=fieldWeights.description;
            else if(type.includes(term))best=fieldWeights.type;
            else if([...expandedTerms].some(alias=>alias!==term&&alias.length>1&&(name.includes(alias)||keywords.includes(alias)||description.includes(alias))))best=fieldWeights.synonym;
            else{
                const tokens=[...name.split(/\s+/),...keywords.split(/\s+/)];
                if(tokens.some(token=>fuzzyTokenMatch(term,token)))best=fieldWeights.name*0.55;
            }
            if(best){score+=best;matched++;}
        });
        if(name===query)score+=35;
        else if(name.includes(query))score+=20;
        if(intent&&normalize(item.type)===normalize(intent))score+=fieldWeights.type;
        // Reward coverage of the query without allowing long descriptions to dominate.
        score+=terms.length?Math.round((matched/terms.length)*15):0;
        return {score,matched};
    };
    const getIcon=type=>({'جامعة':'fa-building-columns','كلية / مدرسة':'fa-school','إقامة':'fa-building','خدمة':'fa-globe','أداة':'fa-calculator'}[type]||'fa-magnifying-glass');
    const escapeHtml=value=>String(value||'').replace(/[&<>'"]/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[char]));
    let activeIndex=-1;
    let activeFilter='all';
    const filterType={tool:'أداة',university:'جامعة',school:'كلية / مدرسة',residence:'إقامة',platform:'خدمة',procedure:'إجراء',faq:'سؤال شائع'};
    const hideResults=()=>{searchResults.style.display='none';searchInput.setAttribute('aria-expanded','false');searchInput.removeAttribute('aria-activedescendant');activeIndex=-1;};
    const updateActive=()=>{const options=[...searchResults.querySelectorAll('[role="option"]')];options.forEach((option,i)=>option.setAttribute('aria-selected',String(i===activeIndex)));if(activeIndex>=0&&options[activeIndex]){options[activeIndex].scrollIntoView({block:'nearest'});searchInput.setAttribute('aria-activedescendant',options[activeIndex].id);}else searchInput.removeAttribute('aria-activedescendant');};
    const renderResults=query=>{
        const normalizedQuery=normalize(query);
        if(normalizedQuery.length<2){
            searchResults.style.display='none';searchResults.innerHTML='';hideResults();return;
        }
        const terms=normalizedQuery.split(/\s+/).filter(Boolean);
        const expandedTerms=new Set(terms);
        synonymGroups.forEach(group=>{
            const aliases=group.map(normalize).filter(Boolean);
            if(aliases.some(alias=>terms.some(term=>alias===term||alias.includes(term)||term.includes(alias))))aliases.forEach(alias=>expandedTerms.add(alias));
        });
        const intent=Object.entries(intentTerms).find(([type,aliases])=>aliases.some(alias=>normalizedQuery.includes(normalize(alias))))?.[0]||null;
        const filtered=activeFilter==='all'?uniqueIndex:uniqueIndex.filter(item=>item.type===filterType[activeFilter]);
        const matches=filtered.map(item=>{
            const result=scoreItem(item,terms,expandedTerms,normalizedQuery,intent);
            return{item,score:result.score,matched:result.matched};
        }).filter(result=>result.score>0)
          .sort((a,b)=>b.score-a.score||b.matched-a.matched||a.item.name.localeCompare(b.item.name,'ar'))
          .slice(0,8);
        activeIndex=-1;searchResults.style.display='block';searchInput.setAttribute('aria-expanded','true');
        if(!matches.length){
            searchResults.innerHTML='<div class="search-result-empty" role="status">لا توجد نتائج في هذا التصنيف. جرّب تصنيفاً آخر أو غيّر عبارة البحث.</div>';
            return;
        }
        const queryParam=encodeURIComponent(query.trim());
        searchResults.innerHTML=matches.map(({item},i)=>`<a id="search-option-${i}" class="search-result-item" role="option" aria-selected="false" href="${escapeHtml(CONFIG.getUrl(item.url))}"><span class="search-result-icon"><i class="fa-solid ${getIcon(item.type)}" aria-hidden="true"></i></span><span class="search-result-content"><strong>${escapeHtml(item.name)}</strong><small><span class="search-result-type">${escapeHtml(item.type)}</span>${item.description?' · '+escapeHtml(item.description).slice(0,110):''}</small></span><i class="fa-solid fa-arrow-left search-result-arrow" aria-hidden="true"></i></a>`).join('')+`<a id="search-option-${matches.length}" class="search-results-footer" role="option" aria-selected="false" href="${CONFIG.getUrl('search.html')}?q=${queryParam}&type=${activeFilter}">عرض كل النتائج (${matches.length} معروضة) <i class="fa-solid fa-arrow-left" aria-hidden="true"></i></a>`;
    };
    searchInput.addEventListener('input',event=>renderResults(event.target.value));
    document.addEventListener('click',event=>{
        const filter=event.target.closest('[data-search-filter]');
        if(filter){
            activeFilter=filter.dataset.searchFilter||'all';
            document.querySelectorAll('[data-search-filter]').forEach(button=>{
                const selected=button===filter;
                button.classList.toggle('is-active',selected);
                button.setAttribute('aria-pressed',String(selected));
            });
            renderResults(searchInput.value);
        }
        const popular=event.target.closest('[data-search-query]');
        if(popular){searchInput.value=popular.dataset.searchQuery||'';searchInput.focus();renderResults(searchInput.value);}
    });
    searchInput.addEventListener('keydown',event=>{const options=searchResults.querySelectorAll('[role="option"]');if(event.key==='Escape'){hideResults();return;}if(searchResults.style.display==='none'||!options.length)return;if(event.key==='ArrowDown'){event.preventDefault();activeIndex=(activeIndex+1)%options.length;updateActive();}else if(event.key==='ArrowUp'){event.preventDefault();activeIndex=(activeIndex-1+options.length)%options.length;updateActive();}else if(event.key==='Enter'&&activeIndex>=0){event.preventDefault();options[activeIndex].click();}});
    document.addEventListener('click',event=>{if(!event.target.closest('.search-box,[data-search-filter],[data-search-query]'))hideResults();});
});
