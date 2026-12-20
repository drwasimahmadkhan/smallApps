(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'big-o-cheat-sheet', name: 'Big-O Cheat Sheet', tagline: 'Complexity of common algorithms and data structures',
    features: ['Sorting algorithms: best, average and worst time, extra space and whether the sort is stable', 'Searching and graph algorithms (binary search, BFS, DFS, Dijkstra, Bellman-Ford, Floyd-Warshall, Kruskal, Prim)',
      'Data structures: access, search, insert and delete for arrays, lists, stacks, queues, hash tables, trees, heaps and tries', 'Type your input size n to see how many steps each growth rate means and roughly how long it takes',
      'Search by name, operation or complexity']
  };

  // [section, name, operation, best, average, worst, extra space, notes] (standard textbook results, e.g. CLRS).
  const ROWS = [
    ['sorting', 'Quicksort', 'sort', 'O(n log n)', 'O(n log n)', 'O(n²)', 'O(log n)', 'Not stable. Worst case on already-sorted input with a naive pivot; random or median-of-three pivots make it rare.'],
    ['sorting', 'Merge sort', 'sort', 'O(n log n)', 'O(n log n)', 'O(n log n)', 'O(n)', 'Stable. Good for linked lists and external (on-disk) sorting.'],
    ['sorting', 'Heapsort', 'sort', 'O(n log n)', 'O(n log n)', 'O(n log n)', 'O(1)', 'Not stable. In place with a guaranteed worst case.'],
    ['sorting', 'Timsort', 'sort', 'O(n)', 'O(n log n)', 'O(n log n)', 'O(n)', 'Stable. Used by Python and Java for objects; fast on partly sorted data.'],
    ['sorting', 'Insertion sort', 'sort', 'O(n)', 'O(n²)', 'O(n²)', 'O(1)', 'Stable. Fast for small or nearly sorted arrays.'],
    ['sorting', 'Selection sort', 'sort', 'O(n²)', 'O(n²)', 'O(n²)', 'O(1)', 'Not stable (array version). Fewest swaps: at most n − 1.'],
    ['sorting', 'Bubble sort', 'sort', 'O(n)', 'O(n²)', 'O(n²)', 'O(1)', 'Stable. Best case needs the early exit when a pass makes no swaps.'],
    ['sorting', 'Counting sort', 'sort', 'O(n + k)', 'O(n + k)', 'O(n + k)', 'O(n + k)', 'Stable. Whole-number keys in a range of size k.'],
    ['sorting', 'Radix sort (LSD)', 'sort', 'O(d·(n + b))', 'O(d·(n + b))', 'O(d·(n + b))', 'O(n + b)', 'Stable. d digits in base b.'],
    ['sorting', 'Bucket sort', 'sort', 'O(n + k)', 'O(n + k)', 'O(n²)', 'O(n + k)', 'Average case assumes evenly spread input; k buckets.'],
    ['searching', 'Linear search', 'find', 'O(1)', 'O(n)', 'O(n)', 'O(1)', 'Works on unsorted data.'],
    ['searching', 'Binary search', 'find', 'O(1)', 'O(log n)', 'O(log n)', 'O(1)', 'Needs a sorted array (iterative version uses O(1) space).'],
    ['searching', 'Breadth-first search (BFS)', 'visit graph', 'O(V + E)', 'O(V + E)', 'O(V + E)', 'O(V)', 'Shortest paths by number of edges in an unweighted graph.'],
    ['searching', 'Depth-first search (DFS)', 'visit graph', 'O(V + E)', 'O(V + E)', 'O(V + E)', 'O(V)', 'Cycle detection, topological order, connected parts.'],
    ['searching', 'Topological sort', 'order graph', 'O(V + E)', 'O(V + E)', 'O(V + E)', 'O(V)', 'Directed graphs without cycles only.'],
    ['searching', 'Dijkstra (binary heap)', 'shortest paths', 'O((V + E) log V)', 'O((V + E) log V)', 'O((V + E) log V)', 'O(V)', 'No negative edge weights. With a Fibonacci heap: O(E + V log V).'],
    ['searching', 'Bellman-Ford', 'shortest paths', 'O(E)', 'O(V·E)', 'O(V·E)', 'O(V)', 'Allows negative weights and detects negative cycles. Best case with early stop.'],
    ['searching', 'Floyd-Warshall', 'all-pairs shortest paths', 'O(V³)', 'O(V³)', 'O(V³)', 'O(V²)', 'Every pair of vertices at once.'],
    ['searching', 'Kruskal', 'minimum spanning tree', 'O(E log E)', 'O(E log E)', 'O(E log E)', 'O(V)', 'Sort edges, join with union-find. E log E = O(E log V).'],
    ['searching', 'Prim (binary heap)', 'minimum spanning tree', 'O(E log V)', 'O(E log V)', 'O(E log V)', 'O(V)', 'With a Fibonacci heap: O(E + V log V).'],
    ['searching', 'Union-find (rank + path compression)', 'union / find', 'O(1)', 'O(α(n))', 'O(log n)', 'O(n)', 'α is the inverse Ackermann function, below 5 for any real n; average is amortised per operation.'],
    ['structures', 'Array', 'access by index', 'O(1)', 'O(1)', 'O(1)', 'O(n)', ''],
    ['structures', 'Array', 'search', 'O(1)', 'O(n)', 'O(n)', '', 'Binary search gives O(log n) if sorted.'],
    ['structures', 'Array', 'insert / delete in the middle', 'O(n)', 'O(n)', 'O(n)', '', 'Items after it must shift.'],
    ['structures', 'Dynamic array (list, vector)', 'append at the end', 'O(1)', 'O(1) amortised', 'O(n)', 'O(n)', 'Worst case when it grows and copies.'],
    ['structures', 'Stack', 'push / pop', 'O(1)', 'O(1)', 'O(1)', 'O(n)', 'Search is O(n).'],
    ['structures', 'Queue', 'enqueue / dequeue', 'O(1)', 'O(1)', 'O(1)', 'O(n)', 'Search is O(n).'],
    ['structures', 'Singly linked list', 'access / search', 'O(1)', 'O(n)', 'O(n)', 'O(n)', ''],
    ['structures', 'Singly linked list', 'insert / delete at the head', 'O(1)', 'O(1)', 'O(1)', '', 'Deleting another node needs the node before it (O(n) to find).'],
    ['structures', 'Doubly linked list', 'insert / delete at a known node', 'O(1)', 'O(1)', 'O(1)', 'O(n)', 'Search is still O(n).'],
    ['structures', 'Hash table', 'search / insert / delete', 'O(1)', 'O(1)', 'O(n)', 'O(n)', 'Worst case when many keys collide; no order.'],
    ['structures', 'Binary search tree (unbalanced)', 'search / insert / delete', 'O(1)', 'O(log n)', 'O(n)', 'O(n)', 'Degrades to a list when keys arrive sorted.'],
    ['structures', 'Balanced tree (AVL, red-black)', 'search / insert / delete', 'O(1)', 'O(log n)', 'O(log n)', 'O(n)', 'Keeps keys in order (min, max, range queries).'],
    ['structures', 'B-tree', 'search / insert / delete', 'O(log n)', 'O(log n)', 'O(log n)', 'O(n)', 'Wide nodes; used by databases and file systems.'],
    ['structures', 'Binary heap', 'find min (or max)', 'O(1)', 'O(1)', 'O(1)', 'O(n)', ''],
    ['structures', 'Binary heap', 'insert', 'O(1)', 'O(1)', 'O(log n)', '', 'Average O(1) for random keys.'],
    ['structures', 'Binary heap', 'delete min (or max)', 'O(log n)', 'O(log n)', 'O(log n)', '', 'Building a heap from n items is O(n).'],
    ['structures', 'Trie (prefix tree)', 'search / insert / delete', 'O(m)', 'O(m)', 'O(m)', 'O(total key length)', 'm is the length of the key, not the number of keys.'],
    ['structures', 'Skip list', 'search / insert / delete', 'O(1)', 'O(log n)', 'O(n)', 'O(n) expected', 'Randomised; worst case is very unlikely.']
  ];
  const SECTIONS = { all: 'Everything', sorting: 'Sorting', searching: 'Searching and graphs', structures: 'Data structures' };

  // Growth rates: name and log10 of the steps for input size n.
  const LOG10 = Math.log10;
  function log10Factorial(n) {
    if (n <= 170) { let s = 0; for (let i = 2; i <= n; i++) s += LOG10(i); return s; }
    // Stirling's series: ln n! = n ln n − n + ½ ln(2πn) + 1/(12n)
    return (n * Math.log(n) - n + 0.5 * Math.log(2 * Math.PI * n) + 1 / (12 * n)) / Math.LN10;
  }
  const CLASSES = [
    ['O(1)', () => 0, 'constant'],
    ['O(log n)', n => LOG10(Math.max(1, Math.log2(n))), 'logarithmic'],
    ['O(n)', n => LOG10(n), 'linear'],
    ['O(n log n)', n => LOG10(n) + LOG10(Math.max(1, Math.log2(n))), 'linearithmic'],
    ['O(n²)', n => 2 * LOG10(n), 'quadratic'],
    ['O(n³)', n => 3 * LOG10(n), 'cubic'],
    ['O(2ⁿ)', n => n * LOG10(2), 'exponential'],
    ['O(n!)', n => log10Factorial(n), 'factorial']
  ];

  function stepsText(lg) {
    if (lg < 15) { const x = Math.pow(10, lg); return x < 100 ? L.fmtSmart(L.round(x, 1), 1) : L.fmt(Math.round(x), 0); }
    return `about 10^${Math.floor(lg)}`;
  }
  function timeText(lg) {
    if (lg < -6) return 'under a microsecond';
    const s = Math.pow(10, Math.min(lg, 300));
    if (s < 1e-3) return `${L.fmtSmart(L.round(s * 1e6, 1), 1)} µs`;
    if (s < 1) return `${L.fmtSmart(L.round(s * 1e3, 1), 1)} ms`;
    if (s < 59.5) return `${L.fmtSmart(L.round(s, 1), 1)} s`;
    if (s < 3570) return `${L.fmtSmart(L.round(s / 60, 1), 1)} minutes`;
    if (s < 84600) return `${L.fmtSmart(L.round(s / 3600, 1), 1)} hours`;
    const years = lg - LOG10(31557600);
    if (s < 31557600 * 0.9986) return `${L.fmtSmart(L.round(s / 86400, 1), 1)} days`;
    if (years < 6) return `${L.fmtSmart(L.round(Math.pow(10, years), 1), 1)} years`;
    return `about 10^${Math.floor(years)} years`;
  }

  const spec = {
    inputs: [
      { id: 'section', label: 'Show', type: 'select', value: 'all', options: Object.keys(SECTIONS).map(k => ({ value: k, label: SECTIONS[k] })) },
      { id: 'search', label: 'Search (name, operation or complexity)', type: 'text', value: '', placeholder: 'heap, insert, n log n' },
      { id: 'n', label: 'Input size n', type: 'number', value: '1000000' },
      { id: 'speed', label: 'Steps per second (rough)', type: 'number', value: '100000000', help: 'About 10^8 simple steps a second is a common rule of thumb for compiled code; interpreted code is slower.' }
    ],
    compute(v) {
      const section = v.section === undefined || v.section === '' ? 'all' : v.section;
      L.choice(SECTIONS, section, 'section');
      const n = L.num(v.n, 'Input size n', { integer: true, min: 1, max: 1e12 });
      const speed = L.num(v.speed, 'Steps per second', { positive: true, max: 1e15 });
      const q = String(v.search === undefined || v.search === null ? '' : v.search).trim().toLowerCase();
      if (q.length > 40) L.fail('Search for at most 40 characters.');
      const norm = s => s.toLowerCase().replace(/²/g, '^2').replace(/³/g, '^3').replace(/·/g, '').replace(/\s+/g, ' ');
      const qn = norm(q).replace(/\^/g, '');
      const rows = ROWS.filter(r => (section === 'all' || r[0] === section) && (!q || norm(r.slice(1).join(' ')).replace(/\^/g, '').includes(qn)));
      if (!rows.length) L.fail(`Nothing matches "${q}". Try a name like "heap" or a complexity like "n log n".`);
      const lgSpeed = LOG10(speed);
      const items = CLASSES.map(([name, f, word]) => {
        const lg = f(n);
        return { label: `${name} ${word}`, value: `${stepsText(lg)} ${lg === 0 ? "step" : "steps"} · ${timeText(lg - lgSpeed)}` };
      });
      return {
        items: [{ label: 'For n =', value: `${L.fmt(n, 0)} at ${L.fmt(speed, 0)} steps a second`, highlight: true }].concat(items),
        table: { caption: `${SECTIONS[section]}${q ? ` matching "${q}"` : ''} (${rows.length})`, columns: ['Name', 'Operation', 'Best', 'Average', 'Worst', 'Extra space', 'Notes'], rows: rows.map(r => r.slice(1)) },
        note: 'Big-O hides constant factors: for small n a "slower" O(n²) method can beat an O(n log n) one. log means log base 2 here; V = vertices, E = edges, k = key range, m = key length. Times assume one step per unit, so treat them as orders of magnitude.'
      };
    }
  };
  return { meta, spec, CLASSES, ROWS, stepsText, timeText, log10Factorial };
});
