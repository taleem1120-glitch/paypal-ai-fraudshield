// React's disabled state takes effect on render. Reserve the operation before
// any asynchronous work so two event callbacks cannot start overlapping writes.
export function createSingleFlight() {
  let active = false;
  return async function run(operation) {
    if (active) return;
    active = true;
    try {
      return await operation();
    } finally {
      active = false;
    }
  };
}
