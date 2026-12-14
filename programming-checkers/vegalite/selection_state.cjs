// A selection store records the reader's chosen range independently of the
// currently visible data rows. Even zero qualifying rows must not reset it.
function preservesBrush(store, expectedRange) {
  if (!Array.isArray(store)) return false;
  if (expectedRange === null) return store.length === 0;
  if (store.length !== 1 || !Array.isArray(expectedRange)) return false;
  const actual = store[0]?.values?.[0];
  return Array.isArray(actual) && actual.length === 2 && expectedRange.length === 2
    && actual.every((value, index) => Number.isFinite(value) && value === expectedRange[index]);
}

function checkBrushPersistence(store, expectedRange) {
  const passed = preservesBrush(store, expectedRange);
  return {id:'persistence', label:'Brush persistence and clearing', passed,
    message:passed?'Requirement satisfied.':'Threshold changes must preserve the selected month range.'};
}

module.exports = {checkBrushPersistence};
