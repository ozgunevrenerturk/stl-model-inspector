const assert=require('node:assert/strict');const {cost,fit}=require('./tools');
assert.equal(cost(100,20,5,100,.3,0,0).total,2.15);
assert.equal(cost(0,0,0,0,0,0,0).total,0);
assert.throws(()=>cost(-1,20,5,100,.3,0,0));assert.throws(()=>cost(NaN,20,5,100,.3,0,0));
assert.equal(fit([30,20,10],[10,20,30]).length,1);assert.equal(fit([31,20,10],[10,20,30]).length,0);assert.equal(fit([1,1,1],[1,1,1]).length,6);assert.throws(()=>fit([0,1,1],[1,1,1]));console.log('8 assertions passed');
