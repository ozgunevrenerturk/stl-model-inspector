(function(root){
'use strict';
function numbers(values){if(values.some(v=>typeof v!=='number'||!Number.isFinite(v)||v<0))throw Error('Enter finite non-negative numbers.');}
function cost(grams,kgPrice,hours,watts,kwh,labour,extra){numbers([...arguments]);const material=grams/1000*kgPrice,energy=hours*watts/1000*kwh,total=material+energy+hours*labour+extra;if(!Number.isFinite(total))throw Error('Result exceeds numeric range.');return {material,energy,total};}
function fit(model,bed){if(model.length!==3||bed.length!==3)throw Error('Three dimensions required.');numbers([...model,...bed]);if([...model,...bed].some(x=>x===0))throw Error('Dimensions must be positive.');const permutations=[[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]];return permutations.filter(p=>p.every((j,i)=>model[j]<=bed[i]));}
const api={cost,fit};if(typeof module!=='undefined')module.exports=api;else root.Tools=api;
})(typeof globalThis!=='undefined'?globalThis:this);
