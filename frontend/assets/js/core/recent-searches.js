(()=>{
  'use strict';
  const cleanQuery=value=>String(value??'').trim();
  function normalize(items,limit=30){
    if(!Array.isArray(items))return [];
    const seen=new Set(),output=[];
    for(const item of items){
      if(typeof item!=='string')continue;
      const query=cleanQuery(item),key=query.toLocaleLowerCase();
      if(!query||seen.has(key))continue;
      seen.add(key);output.push(query);
      if(output.length>=Math.max(1,Number(limit)||30))break;
    }
    return output;
  }
  function read(key,limit=30){
    try{return normalize(JSON.parse(localStorage.getItem(key)||'[]'),limit)}
    catch{return []}
  }
  function add(key,value,limit=30){
    const query=cleanQuery(value);
    if(!query)return read(key,limit);
    const next=[query,...read(key,limit).filter(item=>item.toLocaleLowerCase()!==query.toLocaleLowerCase())].slice(0,Math.max(1,Number(limit)||30));
    try{localStorage.setItem(key,JSON.stringify(next));}catch{}
    return next;
  }
  function clear(key){try{localStorage.removeItem(key);return true}catch{return false}}
  window.MFRecentSearches=Object.freeze({read,add,clear,normalize});
})();
