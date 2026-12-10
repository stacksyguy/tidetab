// Minimal DOM harness executing the actual homepage suggestion script.
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const source=fs.readFileSync(0,'utf8');
class Element {
  constructor(){this.children=[];this.attrs={};this.handlers={};this.value='';this.hidden=false;this.parentNode=null;}
  setAttribute(k,v){this.attrs[k]=v;} removeAttribute(k){delete this.attrs[k];}
  appendChild(x){if(x.parentNode){let a=x.parentNode.children;a.splice(a.indexOf(x),1);}this.children.push(x);x.parentNode=this;return x;}
  append(...xs){xs.forEach(x=>this.appendChild(x));}
  insertBefore(x,y){this.children.splice(this.children.indexOf(y),0,x);x.parentNode=this;}
  replaceChildren(){this.children=[];} scrollIntoView(){}
  addEventListener(k,fn){(this.handlers[k]??=[]).push(fn);}
  emit(k,extra={}){let event={preventDefault(){this.prevented=true;},...extra};for(const f of this.handlers[k]||[])f(event);return event;}
}
const parent=new Element(),form=new Element(),q=new Element(),location={href:''};parent.appendChild(form);form.appendChild(q);
const document={getElementById(id){return id==='q'?q:form;},createElement(){return new Element();},activeElement:q,hasFocus(){return true;}};
const window=new Element();vm.runInNewContext(source,{document,window,location,engine:'https://example.org/?q={query}',Date,Math,encodeURIComponent});
const list=parent.children[0].children[1];q.value='cats';q.emit('input');let state=window.tidetabHomeSuggestionState();
window.tidetabHomeSuggestionShow(state,[{text:'cats & dogs',search:true},{text:'https://cats.test',search:false}]);
assert.equal(list.hidden,false);assert.equal(list.children.length,2);assert.equal(list.children[0].children[1].textContent,'cats & dogs');
assert(q.emit('keydown',{key:'ArrowDown'}).prevented);assert.equal(list.children[0].attrs['aria-selected'],'true');
assert(q.emit('keydown',{key:'Enter'}).prevented);assert.equal(location.href,'https://example.org/?q=cats%20%26%20dogs');assert(list.hidden);
q.value='cats';q.emit('input');state=window.tidetabHomeSuggestionState();
window.tidetabHomeSuggestionShow(state,[{text:'https://cats.test',search:false}]);list.children[0].emit('click');assert.equal(location.href,'https://cats.test');
q.value='cats';q.emit('input');state=window.tidetabHomeSuggestionState();q.value='dogs';q.emit('input');window.tidetabHomeSuggestionShow(state,[{text:'cats food',search:true}]);assert(list.hidden);
state=window.tidetabHomeSuggestionState();window.tidetabHomeSuggestionShow(state,[{text:'<img onerror=bad>',search:true}]);assert.equal(list.children[0].children[1].textContent,'<img onerror=bad>');q.emit('keydown',{key:'Escape'});assert(list.hidden);assert.equal(window.tidetabHomeSuggestionState().focused,false);window.tidetabHomeSuggestionShow(state,[{text:'stale',search:true}]);assert(list.hidden);
q.emit('input');state=window.tidetabHomeSuggestionState();q.emit('blur');window.tidetabHomeSuggestionShow(state,[{text:'late',search:true}]);assert(list.hidden);
