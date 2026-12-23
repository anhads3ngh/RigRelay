// Test the dashboard's actual script with lightweight DOM and fetch substitutes.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = require('node:fs').readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0];
const elements = {};
const get = id => elements[id] ??= {value:'R01'};
let response = {points:[],now:100,limit:18000,rejects:{}};
const context = vm.createContext({
  document:{getElementById:get,querySelector:get},
  AbortSignal, setInterval:()=>{}, fetch:async()=>({json:async()=>response})
});
vm.runInContext(source,context);
(async()=>{
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(get('status').textContent,'Waiting for data');
  response.points.push({ts:90,kpa:18500,rpm:100,flow:32,flag:'HIGH'});
  await context.poll();
  assert.match(get('status').textContent,/Stale/);
  response.now=91;
  await context.poll();
  assert.equal(get('status').textContent,'Above marker');
  assert.match(get('svg').innerHTML,/circle/);
  get('pause').onclick();
  await context.poll();
  assert.equal(get('status').textContent,'Paused');
  context.fetch=async()=>{throw Error()};
  get('pause').onclick();
  await new Promise(resolve=>setImmediate(resolve));
  assert.match(get('status').textContent,/Disconnected/);
  console.log('Display checks passed');
})();
