(()=>{
  'use strict';
  const FAVORITES_KEY='musicFinderFavoritePodcastsV1';
  const DISCOVER_KEY='musicFinderPodcastDiscoverV1';
  const clean=(value,max)=>String(value??'').trim().slice(0,max);
  function normalizePodcast(value){
    if(!value||typeof value!=='object')return null;
    const id=Number(value.id),title=clean(value.title,300);
    if(!Number.isSafeInteger(id)||id<=0||!title)return null;
    const https=value=>{try{const url=new URL(String(value||''));return url.protocol==='https:'&&!url.username&&!url.password?url.href:''}catch{return ''}};
    return {id,title,artist:clean(value.artist,200),image:https(value.image),genre:clean(value.genre,100),episode_count:Number.isFinite(Number(value.episode_count))?Math.max(0,Math.floor(Number(value.episode_count))):null,apple_url:https(value.apple_url)};
  }
  function readFavorites(){try{const data=JSON.parse(localStorage.getItem(FAVORITES_KEY)||'[]');if(!Array.isArray(data))return [];const seen=new Set(),items=[];for(const value of data){const item=normalizePodcast(value);if(!item||seen.has(item.id))continue;seen.add(item.id);items.push(item);if(items.length===100)break}return items}catch{return []}}
  function writeFavorites(items){try{localStorage.setItem(FAVORITES_KEY,JSON.stringify(items.slice(0,100)));return true}catch{return false}}
  function isFavorite(id){return readFavorites().some(item=>item.id===Number(id))}
  function toggleFavorite(value){const item=normalizePodcast(value);if(!item)return {ok:false,favorite:false,items:readFavorites()};const items=readFavorites(),index=items.findIndex(entry=>entry.id===item.id);if(index>=0){items.splice(index,1);return {ok:writeFavorites(items),favorite:false,items}}items.unshift(item);return {ok:writeFavorites(items),favorite:true,items:items.slice(0,100)}}
  function readDiscover(){try{const data=JSON.parse(localStorage.getItem(DISCOVER_KEY)||'{}');if(!data||typeof data!=='object')return {query:'',selected:null};return {query:clean(data.query,100),selected:normalizePodcast(data.selected)}}catch{return {query:'',selected:null}}}
  function saveQuery(query){const current=readDiscover(),next=clean(query,100);try{localStorage.setItem(DISCOVER_KEY,JSON.stringify({query:next,selected:current.query===next?current.selected:null}))}catch{}}
  function saveSelection(podcast,query){const item=normalizePodcast(podcast);if(!item)return false;const current=readDiscover(),nextQuery=clean(query,100);try{localStorage.setItem(DISCOVER_KEY,JSON.stringify({query:nextQuery,selected:item}));return true}catch{return false}}
  function clearSelection(){const current=readDiscover();try{localStorage.setItem(DISCOVER_KEY,JSON.stringify({query:current.query,selected:null}));return true}catch{return false}}
  window.MFPodcastLibrary=Object.freeze({FAVORITES_KEY,DISCOVER_KEY,normalizePodcast,readFavorites,isFavorite,toggleFavorite,readDiscover,saveQuery,saveSelection,clearSelection});
})();
