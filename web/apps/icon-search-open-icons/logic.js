(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const SET = { name: 'Feather Icons', version: '4.29.0', author: 'Cole Bemis', licence: 'MIT' };

  /*
   * Icon data: a subset of Feather Icons 4.29.0 (MIT licence, copyright (c) 2013-2017 Cole Bemis;
   * the licence text is in LICENSE-feather.txt next to this file). Brand logos are left out.
   * Each line: name|search words|shapes. Shapes are separated by ";" and written as
   * kind:numbers, on Feather's 24 x 24 grid. The search words were written for this app.
   */
  const DATA = `activity|pulse heartbeat health monitor|polyline:22 12 18 12 15 21 9 3 6 12 2 12
airplay|cast stream screen tv|path:M5 17H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-1;polygon:12 15 17 21 7 21 12 15
alert-circle|warning error alarm caution|circle:12 12 10;line:12 8 12 12;line:12 16 12.01 16
alert-octagon|warning error stop caution|polygon:7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2;line:12 8 12 12;line:12 16 12.01 16
alert-triangle|warning error caution danger|path:M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z;line:12 9 12 13;line:12 17 12.01 17
align-center|text alignment middle|line:18 10 6 10;line:21 6 3 6;line:21 14 3 14;line:18 18 6 18
align-justify|text alignment|line:21 10 3 10;line:21 6 3 6;line:21 14 3 14;line:21 18 3 18
align-left|text alignment|line:17 10 3 10;line:21 6 3 6;line:21 14 3 14;line:17 18 3 18
align-right|text alignment|line:21 10 7 10;line:21 6 3 6;line:21 14 3 14;line:21 18 7 18
anchor|ship boat sea port|circle:12 5 3;line:12 22 12 8;path:M5 12H2a10 10 0 0 0 20 0h-3
archive|box storage index files|polyline:21 8 21 21 3 21 3 8;rect:1 3 22 5;line:10 12 14 12
arrow-down|direction down south|line:12 5 12 19;polyline:19 12 12 19 5 12
arrow-down-circle|direction down south|circle:12 12 10;polyline:8 12 12 16 16 12;line:12 8 12 16
arrow-down-left|direction diagonal|line:17 7 7 17;polyline:17 17 7 17 7 7
arrow-down-right|direction diagonal|line:7 7 17 17;polyline:17 7 17 17 7 17
arrow-left|direction back previous west|line:19 12 5 12;polyline:12 19 5 12 12 5
arrow-left-circle|direction back previous west|circle:12 12 10;polyline:12 8 8 12 12 16;line:16 12 8 12
arrow-right|direction next forward east|line:5 12 19 12;polyline:12 5 19 12 12 19
arrow-right-circle|direction next forward east|circle:12 12 10;polyline:12 16 16 12 12 8;line:8 12 16 12
arrow-up|direction up north|line:12 19 12 5;polyline:5 12 12 5 19 12
arrow-up-circle|direction up north|circle:12 12 10;polyline:16 12 12 8 8 12;line:12 16 12 8
arrow-up-left|direction diagonal|line:17 17 7 7;polyline:7 17 7 7 17 7
arrow-up-right|direction diagonal external|line:7 17 17 7;polyline:7 7 17 7 17 17
at-sign|email mention address|circle:12 12 4;path:M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-3.92 7.94
award|achievement badge prize medal|circle:12 8 7;polyline:8.21 13.89 7 23 12 20 17 23 15.79 13.88
bar-chart|statistics graph data|line:12 20 12 10;line:18 20 18 4;line:6 20 6 16
bar-chart-2|statistics graph data|line:18 20 18 10;line:12 20 12 4;line:6 20 6 14
battery|power charge energy|rect:1 6 18 12 2 2;line:23 13 23 11
battery-charging|power charge energy electricity|path:M5 18H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h3.19M15 6h2a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-3.19;line:23 13 23 11;polyline:11 6 7 12 13 12 9 18
bell|alarm notification reminder|path:M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9;path:M13.73 21a2 2 0 0 1-3.46 0
bell-off|alarm notification silent mute|path:M13.73 21a2 2 0 0 1-3.46 0;path:M18.63 13A17.89 17.89 0 0 1 18 8;path:M6.26 6.26A5.86 5.86 0 0 0 6 8c0 7-3 9-3 9h14;path:M18 8a6 6 0 0 0-9.33-5;line:1 1 23 23
bluetooth|wireless connection|polyline:6.5 6.5 17.5 17.5 12 23 12 1 17.5 6.5 6.5 17.5
bold|text format strong|path:M6 4h8a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z;path:M6 12h9a4 4 0 0 1 4 4 4 4 0 0 1-4 4H6z
book|read library study|path:M4 19.5A2.5 2.5 0 0 1 6.5 17H20;path:M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z
book-open|read library study|path:M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z;path:M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z
bookmark|save favourite read later|path:M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z
box|package parcel cube delivery|path:M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z;polyline:3.27 6.96 12 12.01 20.73 6.96;line:12 22.08 12 12
briefcase|work job business bag office|rect:2 7 20 14 2 2;path:M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16
calendar|date schedule event day|rect:3 4 18 18 2 2;line:16 2 16 6;line:8 2 8 6;line:3 10 21 10
camera|photo picture image|path:M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z;circle:12 13 4
camera-off|photo picture disabled|line:1 1 23 23;path:M21 21H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h3m3-3h6l2 3h4a2 2 0 0 1 2 2v9.34m-7.72-2.06a4 4 0 1 1-5.56-5.56
cast|stream screen chromecast broadcast|path:M2 16.1A5 5 0 0 1 5.9 20M2 12.05A9 9 0 0 1 9.95 20M2 8V6a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-6;line:2 20 2.01 20
check|tick done ok yes correct|polyline:20 6 9 17 4 12
check-circle|tick done ok yes success|path:M22 11.08V12a10 10 0 1 1-5.93-9.14;polyline:22 4 12 14.01 9 11.01
check-square|tick done checkbox todo|polyline:9 11 12 14 22 4;path:M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11
chevron-down|arrow expand dropdown|polyline:6 9 12 15 18 9
chevron-left|arrow back previous|polyline:15 18 9 12 15 6
chevron-right|arrow next forward|polyline:9 18 15 12 9 6
chevron-up|arrow collapse|polyline:18 15 12 9 6 15
chevrons-down|arrow double|polyline:7 13 12 18 17 13;polyline:7 6 12 11 17 6
chevrons-left|arrow double rewind|polyline:11 17 6 12 11 7;polyline:18 17 13 12 18 7
chevrons-right|arrow double forward|polyline:13 17 18 12 13 7;polyline:6 17 11 12 6 7
chevrons-up|arrow double|polyline:17 11 12 6 7 11;polyline:17 18 12 13 7 18
circle|shape round dot|circle:12 12 10
clipboard|copy paste notes|path:M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2;rect:8 2 8 4 1 1
clock|time watch hour alarm|circle:12 12 10;polyline:12 6 12 12 16 14
cloud|weather sky storage|path:M18 10h-1.26A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z
cloud-drizzle|weather rain|line:8 19 8 21;line:8 13 8 15;line:16 19 16 21;line:16 13 16 15;line:12 21 12 23;line:12 15 12 17;path:M20 16.58A5 5 0 0 0 18 7h-1.26A8 8 0 1 0 4 15.25
cloud-lightning|weather storm thunder bolt|path:M19 16.9A5 5 0 0 0 18 7h-1.26a8 8 0 1 0-11.62 9;polyline:13 11 9 17 15 17 11 23
cloud-off|weather offline disconnected|path:M22.61 16.95A5 5 0 0 0 18 10h-1.26a8 8 0 0 0-7.05-6M5 5a8 8 0 0 0 4 15h9a5 5 0 0 0 1.7-.3;line:1 1 23 23
cloud-rain|weather rain monsoon|line:16 13 16 21;line:8 13 8 21;line:12 15 12 23;path:M20 16.58A5 5 0 0 0 18 7h-1.26A8 8 0 1 0 4 15.25
cloud-snow|weather snow winter|path:M20 17.58A5 5 0 0 0 18 8h-1.26A8 8 0 1 0 4 16.25;line:8 16 8.01 16;line:8 20 8.01 20;line:12 18 12.01 18;line:12 22 12.01 22;line:16 16 16.01 16;line:16 20 16.01 20
code|programming html brackets developer|polyline:16 18 22 12 16 6;polyline:8 6 2 12 8 18
coffee|drink cup tea chai break|path:M18 8h1a4 4 0 0 1 0 8h-1;path:M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z;line:6 1 6 4;line:10 1 10 4;line:14 1 14 4
columns|layout grid split|path:M12 3h7a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-7m0-18H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h7m0-18v18
command|keyboard mac shortcut|path:M18 3a3 3 0 0 0-3 3v12a3 3 0 0 0 3 3 3 3 0 0 0 3-3 3 3 0 0 0-3-3H6a3 3 0 0 0-3 3 3 3 0 0 0 3 3 3 3 0 0 0 3-3V6a3 3 0 0 0-3-3 3 3 0 0 0-3 3 3 3 0 0 0 3 3h12a3 3 0 0 0 3-3 3 3 0 0 0-3-3z
compass|direction navigation north|circle:12 12 10;polygon:16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76
copy|duplicate clone clipboard|rect:9 9 13 13 2 2;path:M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1
corner-down-left|arrow return enter|polyline:9 10 4 15 9 20;path:M20 4v7a4 4 0 0 1-4 4H4
corner-down-right|arrow|polyline:15 10 20 15 15 20;path:M4 4v7a4 4 0 0 0 4 4h12
corner-left-down|arrow|polyline:14 15 9 20 4 15;path:M20 4h-7a4 4 0 0 0-4 4v12
corner-left-up|arrow|polyline:14 9 9 4 4 9;path:M20 20h-7a4 4 0 0 1-4-4V4
corner-right-down|arrow|polyline:10 15 15 20 20 15;path:M4 4h7a4 4 0 0 1 4 4v12
corner-right-up|arrow|polyline:10 9 15 4 20 9;path:M4 20h7a4 4 0 0 0 4-4V4
corner-up-left|arrow undo reply|polyline:9 14 4 9 9 4;path:M20 20v-7a4 4 0 0 0-4-4H4
corner-up-right|arrow redo forward|polyline:15 14 20 9 15 4;path:M4 20v-7a4 4 0 0 1 4-4h12
cpu|processor chip computer hardware|rect:4 4 16 16 2 2;rect:9 9 6 6;line:9 1 9 4;line:15 1 15 4;line:9 20 9 23;line:15 20 15 23;line:20 9 23 9;line:20 14 23 14;line:1 9 4 9;line:1 14 4 14
credit-card|payment money bank card purchase|rect:1 4 22 16 2 2;line:1 10 23 10
crop|photo edit trim|path:M6.13 1L6 16a2 2 0 0 0 2 2h15;path:M1 6.13L16 6a2 2 0 0 1 2 2v15
crosshair|aim target gps location|circle:12 12 10;line:22 12 18 12;line:6 12 2 12;line:12 6 12 2;line:12 22 12 18
database|storage data server sql|ellipse:12 5 9 3;path:M21 12c0 1.66-4 3-9 3s-9-1.34-9-3;path:M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5
delete|backspace remove erase|path:M21 4H8l-7 8 7 8h13a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2z;line:18 9 12 15;line:12 9 18 15
disc|cd album music record|circle:12 12 10;circle:12 12 3
divide|maths division calculator|circle:12 6 2;line:5 12 19 12;circle:12 18 2
dollar-sign|money currency price cost payment|line:12 1 12 23;path:M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6
download|save get file arrow|path:M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4;polyline:7 10 12 15 17 10;line:12 15 12 3
download-cloud|save get cloud|polyline:8 17 12 21 16 17;line:12 12 12 21;path:M20.88 18.09A5 5 0 0 0 18 9h-1.26A8 8 0 1 0 3 16.29
droplet|water drop liquid blood|path:M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z
edit|pencil write change|path:M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7;path:M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z
edit-2|pencil write change|path:M17 3a2.828 2.828 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z
edit-3|pencil write change sign|path:M12 20h9;path:M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z
external-link|open new window link|path:M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6;polyline:15 3 21 3 21 9;line:10 14 21 3
eye|view show visible watch|path:M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z;circle:12 12 3
eye-off|hide hidden invisible|path:M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24;line:1 1 23 23
fast-forward|media music video skip|polygon:13 19 22 12 13 5 13 19;polygon:2 19 11 12 2 5 2 19
feather|write pen quill light|path:M20.24 12.24a6 6 0 0 0-8.49-8.49L5 10.5V19h8.5z;line:16 8 2 22;line:17.5 15 9 15
file|document paper page|path:M13 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z;polyline:13 2 13 9 20 9
file-minus|document remove delete|path:M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z;polyline:14 2 14 8 20 8;line:9 15 15 15
file-plus|document add new|path:M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z;polyline:14 2 14 8 20 8;line:12 18 12 12;line:9 15 15 15
file-text|document paper page notes|path:M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z;polyline:14 2 14 8 20 8;line:16 13 8 13;line:16 17 8 17;polyline:10 9 9 9 8 9
film|movie video cinema reel|rect:2 2 20 20 2.18 2.18;line:7 2 7 22;line:17 2 17 22;line:2 12 22 12;line:2 7 7 7;line:2 17 7 17;line:17 17 22 17;line:17 7 22 7
filter|funnel sort refine|polygon:22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3
flag|report country mark|path:M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z;line:4 22 4 15
folder|directory files|path:M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z
folder-minus|directory remove|path:M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z;line:9 14 15 14
folder-plus|directory add new|path:M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z;line:12 11 12 17;line:9 14 15 14
frown|sad emoji face unhappy|circle:12 12 10;path:M16 16s-1.5-2-4-2-4 2-4 2;line:9 9 9.01 9;line:15 9 15.01 9
gift|present birthday eid box|polyline:20 12 20 22 4 22 4 12;rect:2 7 20 5;line:12 22 12 7;path:M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7z;path:M12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z
git-branch|code version control|line:6 3 6 15;circle:18 6 3;circle:6 18 3;path:M18 9a9 9 0 0 1-9 9
git-commit|code version control|circle:12 12 4;line:1.05 12 7 12;line:17.01 12 22.96 12
git-merge|code version control|circle:18 18 3;circle:6 6 3;path:M6 21V9a9 9 0 0 0 9 9
git-pull-request|code version control|circle:18 18 3;circle:6 6 3;path:M13 6h3a2 2 0 0 1 2 2v7;line:6 9 6 21
globe|world earth internet language web|circle:12 12 10;line:2 12 22 12;path:M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z
grid|layout table apps tiles|rect:3 3 7 7;rect:14 3 7 7;rect:14 14 7 7;rect:3 14 7 7
hard-drive|storage disk computer|line:22 12 2 12;path:M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z;line:6 16 6.01 16;line:10 16 10.01 16
hash|hashtag number pound|line:4 9 20 9;line:4 15 20 15;line:10 3 8 21;line:16 3 14 21
headphones|music audio listen|path:M3 18v-6a9 9 0 0 1 18 0v6;path:M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z
heart|like love favourite health|path:M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z
help-circle|question support faq|circle:12 12 10;path:M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3;line:12 17 12.01 17
hexagon|shape polygon|path:M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z
home|house main start building|path:M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z;polyline:9 22 9 12 15 12 15 22
image|picture photo gallery|rect:3 3 18 18 2 2;circle:8.5 8.5 1.5;polyline:21 15 16 10 5 21
inbox|mail email tray|polyline:22 12 16 12 14 15 10 15 8 12 2 12;path:M5.45 5.11L2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z
info|information about help|circle:12 12 10;line:12 16 12 12;line:12 8 12.01 8
italic|text format emphasis|line:19 4 10 4;line:14 20 5 20;line:15 4 9 20
key|password login access security|path:M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4
layers|stack arrange design|polygon:12 2 2 7 12 12 22 7 12 2;polyline:2 17 12 22 22 17;polyline:2 12 12 17 22 12
layout|grid template page|rect:3 3 18 18 2 2;line:3 9 21 9;line:9 21 9 9
link|chain url hyperlink|path:M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71;path:M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71
link-2|chain url hyperlink|path:M15 7h3a5 5 0 0 1 5 5 5 5 0 0 1-5 5h-3m-6 0H6a5 5 0 0 1-5-5 5 5 0 0 1 5-5h3;line:8 12 16 12
list|items bullets menu todo|line:8 6 21 6;line:8 12 21 12;line:8 18 21 18;line:3 6 3.01 6;line:3 12 3.01 12;line:3 18 3.01 18
loader|loading spinner wait progress|line:12 2 12 6;line:12 18 12 22;line:4.93 4.93 7.76 7.76;line:16.24 16.24 19.07 19.07;line:2 12 6 12;line:18 12 22 12;line:4.93 19.07 7.76 16.24;line:16.24 7.76 19.07 4.93
lock|security password private closed|rect:3 11 18 11 2 2;path:M7 11V7a5 5 0 0 1 10 0v4
log-in|sign in enter login|path:M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4;polyline:10 17 15 12 10 7;line:15 12 3 12
log-out|sign out exit logout|path:M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4;polyline:16 17 21 12 16 7;line:21 12 9 12
mail|email message letter envelope|path:M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z;polyline:22 6 12 13 2 6
map|location travel directions|polygon:1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6;line:8 2 8 18;line:16 6 16 22
map-pin|location place marker address gps|path:M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z;circle:12 10 3
maximize|fullscreen expand|path:M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3
maximize-2|fullscreen expand arrows|polyline:15 3 21 3 21 9;polyline:9 21 3 21 3 15;line:21 3 14 10;line:3 21 10 14
meh|emoji face neutral|circle:12 12 10;line:8 15 16 15;line:9 9 9.01 9;line:15 9 15.01 9
menu|hamburger navigation bars|line:3 12 21 12;line:3 6 21 6;line:3 18 21 18
message-circle|chat comment bubble talk|path:M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z
message-square|chat comment bubble talk|path:M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z
mic|microphone record voice audio|path:M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z;path:M19 10v2a7 7 0 0 1-14 0v-2;line:12 19 12 23;line:8 23 16 23
mic-off|microphone mute silent|line:1 1 23 23;path:M9 9v3a3 3 0 0 0 5.12 2.12M15 9.34V4a3 3 0 0 0-5.94-.6;path:M17 16.95A7 7 0 0 1 5 12v-2m14 0v2a7 7 0 0 1-.11 1.23;line:12 19 12 23;line:8 23 16 23
minimize|exit fullscreen shrink|path:M8 3v3a2 2 0 0 1-2 2H3m18 0h-3a2 2 0 0 1-2-2V3m0 18v-3a2 2 0 0 1 2-2h3M3 16h3a2 2 0 0 1 2 2v3
minimize-2|exit fullscreen shrink arrows|polyline:4 14 10 14 10 20;polyline:20 10 14 10 14 4;line:14 10 21 3;line:3 21 10 14
minus|subtract remove less|line:5 12 19 12
minus-circle|subtract remove less|circle:12 12 10;line:8 12 16 12
minus-square|subtract remove collapse|rect:3 3 18 18 2 2;line:8 12 16 12
monitor|screen computer desktop display tv|rect:2 3 20 14 2 2;line:8 21 16 21;line:12 17 12 21
moon|night dark mode sleep|path:M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z
more-horizontal|dots options menu ellipsis|circle:12 12 1;circle:19 12 1;circle:5 12 1
more-vertical|dots options menu kebab|circle:12 12 1;circle:12 5 1;circle:12 19 1
mouse-pointer|cursor click arrow|path:M3 3l7.07 16.97 2.51-7.39 7.39-2.51L3 3z;path:M13 13l6 6
move|drag arrows position|polyline:5 9 2 12 5 15;polyline:9 5 12 2 15 5;polyline:15 19 12 22 9 19;polyline:19 9 22 12 19 15;line:2 12 22 12;line:12 2 12 22
music|song audio note sound|path:M9 18V5l12-2v13;circle:6 18 3;circle:18 16 3
navigation|location direction gps arrow|polygon:3 11 22 2 13 21 11 13 3 11
navigation-2|location direction gps arrow|polygon:12 2 19 21 12 17 5 21 12 2
octagon|shape stop|polygon:7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2
package|box parcel delivery order product|line:16.5 9.4 7.5 4.21;path:M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z;polyline:3.27 6.96 12 12.01 20.73 6.96;line:12 22.08 12 12
paperclip|attachment attach file|path:M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48
pause|media music video stop|rect:6 4 4 16;rect:14 4 4 16
pause-circle|media music video|circle:12 12 10;line:10 15 10 9;line:14 15 14 9
pen-tool|design vector draw bezier|path:M12 19l7-7 3 3-7 7-3-3z;path:M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z;path:M2 2l7.586 7.586;circle:11 11 2
percent|discount sale maths|line:19 5 5 19;circle:6.5 6.5 2.5;circle:17.5 17.5 2.5
phone|call telephone mobile contact|path:M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z
pie-chart|statistics graph data share|path:M21.21 15.89A10 10 0 1 1 8 2.83;path:M22 12A10 10 0 0 0 12 2v10z
play|media music video start|polygon:5 3 19 12 5 21 5 3
play-circle|media music video start|circle:12 12 10;polygon:10 8 16 12 10 16 10 8
plus|add new create more|line:12 5 12 19;line:5 12 19 12
plus-circle|add new create|circle:12 12 10;line:12 8 12 16;line:8 12 16 12
plus-square|add new create expand|rect:3 3 18 18 2 2;line:12 8 12 16;line:8 12 16 12
pocket|save later logo|path:M4 3h16a2 2 0 0 1 2 2v6a10 10 0 0 1-10 10A10 10 0 0 1 2 11V5a2 2 0 0 1 2-2z;polyline:8 10 12 14 16 10
power|on off switch shutdown|path:M18.36 6.64a9 9 0 1 1-12.73 0;line:12 2 12 12
printer|print paper document|polyline:6 9 6 2 18 2 18 9;path:M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2;rect:6 14 12 8
radio|signal broadcast live|circle:12 12 2;path:M16.24 7.76a6 6 0 0 1 0 8.49m-8.48-.01a6 6 0 0 1 0-8.49m11.31-2.82a10 10 0 0 1 0 14.14m-14.14 0a10 10 0 0 1 0-14.14
refresh-ccw|reload sync arrows|polyline:1 4 1 10 7 10;polyline:23 20 23 14 17 14;path:M20.49 9A9 9 0 0 0 5.64 5.64L1 10m22 4l-4.64 4.36A9 9 0 0 1 3.51 15
refresh-cw|reload sync arrows|polyline:23 4 23 10 17 10;polyline:1 20 1 14 7 14;path:M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15
repeat|loop again cycle|polyline:17 1 21 5 17 9;path:M3 11V9a4 4 0 0 1 4-4h14;polyline:7 23 3 19 7 15;path:M21 13v2a4 4 0 0 1-4 4H3
rewind|media music video back|polygon:11 19 2 12 11 5 11 19;polygon:22 19 13 12 22 5 22 19
rotate-ccw|undo turn left arrow|polyline:1 4 1 10 7 10;path:M3.51 15a9 9 0 1 0 2.13-9.36L1 10
rotate-cw|redo turn right arrow|polyline:23 4 23 10 17 10;path:M20.49 15a9 9 0 1 1-2.12-9.36L23 10
rss|feed news blog subscribe|path:M4 11a9 9 0 0 1 9 9;path:M4 4a16 16 0 0 1 16 16;circle:5 19 1
save|floppy disk store keep|path:M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z;polyline:17 21 17 13 7 13 7 21;polyline:7 3 7 8 15 8
scissors|cut tailor|circle:6 6 3;circle:6 18 3;line:20 4 8.12 15.88;line:14.47 14.48 20 20;line:8.12 8.12 12 12
search|find magnifier look zoom|circle:11 11 8;line:21 21 16.65 16.65
send|message paper plane submit|line:22 2 11 13;polygon:22 2 15 22 11 13 2 9 22 2
server|hosting rack computer|rect:2 2 20 8 2 2;rect:2 14 20 8 2 2;line:6 6 6.01 6;line:6 18 6.01 18
settings|gear cog preferences options|circle:12 12 3;path:M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z
share|export send upload|path:M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8;polyline:16 6 12 2 8 6;line:12 2 12 15
share-2|social network connect|circle:18 5 3;circle:6 12 3;circle:18 19 3;line:8.59 13.51 15.42 17.49;line:15.41 6.51 8.59 10.49
shield|security protect safe|path:M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z
shield-off|security unprotected|path:M19.69 14a6.9 6.9 0 0 0 .31-2V5l-8-3-3.16 1.18;path:M4.73 4.73L4 5v7c0 6 8 10 8 10a20.29 20.29 0 0 0 5.62-4.38;line:1 1 23 23
shopping-bag|shop buy store ecommerce|path:M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z;line:3 6 21 6;path:M16 10a4 4 0 0 1-8 0
shopping-cart|shop buy basket trolley ecommerce|circle:9 21 1;circle:20 21 1;path:M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6
shuffle|random mix music|polyline:16 3 21 3 21 8;line:4 20 21 3;polyline:21 16 21 21 16 21;line:15 15 21 21;line:4 4 9 9
sidebar|layout panel column|rect:3 3 18 18 2 2;line:9 3 9 21
skip-back|media music previous|polygon:19 20 9 12 19 4 19 20;line:5 19 5 5
skip-forward|media music next|polygon:5 4 15 12 5 20 5 4;line:19 5 19 19
slash|ban block forbidden cancel|circle:12 12 10;line:4.93 4.93 19.07 19.07
sliders|settings controls adjust equalizer|line:4 21 4 14;line:4 10 4 3;line:12 21 12 12;line:12 8 12 3;line:20 21 20 16;line:20 12 20 3;line:1 14 7 14;line:9 8 15 8;line:17 16 23 16
smartphone|mobile phone cell device|rect:5 2 14 20 2 2;line:12 18 12.01 18
smile|happy emoji face|circle:12 12 10;path:M8 14s1.5 2 4 2 4-2 4-2;line:9 9 9.01 9;line:15 9 15.01 9
speaker|audio sound music|rect:4 2 16 20 2 2;circle:12 14 4;line:12 6 12.01 6
square|shape box stop|rect:3 3 18 18 2 2
star|favourite rating bookmark|polygon:12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2
stop-circle|media end record|circle:12 12 10;rect:9 9 6 6
sun|weather day light mode bright|circle:12 12 5;line:12 1 12 3;line:12 21 12 23;line:4.22 4.22 5.64 5.64;line:18.36 18.36 19.78 19.78;line:1 12 3 12;line:21 12 23 12;line:4.22 19.78 5.64 18.36;line:18.36 5.64 19.78 4.22
sunrise|morning dawn fajr weather|path:M17 18a5 5 0 0 0-10 0;line:12 2 12 9;line:4.22 10.22 5.64 11.64;line:1 18 3 18;line:21 18 23 18;line:18.36 11.64 19.78 10.22;line:23 22 1 22;polyline:8 6 12 2 16 6
sunset|evening dusk maghrib weather|path:M17 18a5 5 0 0 0-10 0;line:12 9 12 2;line:4.22 10.22 5.64 11.64;line:1 18 3 18;line:21 18 23 18;line:18.36 11.64 19.78 10.22;line:23 22 1 22;polyline:16 5 12 9 8 5
table|spreadsheet grid data rows|path:M9 3H5a2 2 0 0 0-2 2v4m6-6h10a2 2 0 0 1 2 2v4M9 3v18m0 0h10a2 2 0 0 0 2-2V9M9 21H5a2 2 0 0 1-2-2V9m0 0h18
tablet|device ipad screen|rect:4 2 16 20 2 2;line:12 18 12.01 18
tag|label price category|path:M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z;line:7 7 7.01 7
target|goal aim bullseye|circle:12 12 10;circle:12 12 6;circle:12 12 2
terminal|command line console code shell|polyline:4 17 10 11 4 5;line:12 19 20 19
thermometer|temperature weather fever|path:M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z
thumbs-down|dislike bad no|path:M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h2.67A2.31 2.31 0 0 1 22 4v7a2.31 2.31 0 0 1-2.33 2H17
thumbs-up|like good yes approve|path:M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3
toggle-left|switch off setting|rect:1 5 22 14 7 7;circle:8 12 3
toggle-right|switch on setting|rect:1 5 22 14 7 7;circle:16 12 3
tool|wrench spanner repair settings fix|path:M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z
trash|delete remove bin garbage|polyline:3 6 5 6 21 6;path:M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2
trash-2|delete remove bin garbage|polyline:3 6 5 6 21 6;path:M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2;line:10 11 10 17;line:14 11 14 17
trending-down|graph decrease loss chart|polyline:23 18 13.5 8.5 8.5 13.5 1 6;polyline:17 18 23 18 23 12
trending-up|graph increase growth profit chart|polyline:23 6 13.5 15.5 8.5 10.5 1 18;polyline:17 6 23 6 23 12
triangle|shape delta warning|path:M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z
truck|delivery shipping transport lorry|rect:1 3 15 13;polygon:16 8 20 8 23 11 23 16 16 16 16 8;circle:5.5 18.5 2.5;circle:18.5 18.5 2.5
tv|television screen display|rect:2 7 20 15 2 2;polyline:17 2 12 7 7 2
type|text font typography|polyline:4 7 4 4 20 4 20 7;line:9 20 15 20;line:12 4 12 20
umbrella|rain weather protection insurance|path:M23 12a11.05 11.05 0 0 0-22 0zm-5 7a3 3 0 0 1-6 0v-7
underline|text format|path:M6 3v7a6 6 0 0 0 6 6 6 6 0 0 0 6-6V3;line:4 21 20 21
unlock|security open unlocked|rect:3 11 18 11 2 2;path:M7 11V7a5 5 0 0 1 9.9-1
upload|send put file arrow|path:M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4;polyline:17 8 12 3 7 8;line:12 3 12 15
upload-cloud|send put cloud backup|polyline:16 16 12 12 8 16;line:12 12 12 21;path:M20.39 18.39A5 5 0 0 0 18 9h-1.26A8 8 0 1 0 3 16.3;polyline:16 16 12 12 8 16
user|person account profile avatar|path:M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2;circle:12 7 4
user-check|person verified approved|path:M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2;circle:8.5 7 4;polyline:17 11 19 13 23 9
user-minus|person remove delete|path:M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2;circle:8.5 7 4;line:23 11 17 11
user-plus|person add new invite|path:M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2;circle:8.5 7 4;line:20 8 20 14;line:23 11 17 11
user-x|person remove block|path:M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2;circle:8.5 7 4;line:18 8 23 13;line:23 8 18 13
users|people group team family|path:M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2;circle:9 7 4;path:M23 21v-2a4 4 0 0 0-3-3.87;path:M16 3.13a4 4 0 0 1 0 7.75
video|camera film movie record|polygon:23 7 16 12 23 17 23 7;rect:1 5 15 14 2 2
video-off|camera film disabled|path:M16 16v1a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h2m5.66 0H14a2 2 0 0 1 2 2v3.34l1 1L23 7v10;line:1 1 23 23
voicemail|phone message audio|circle:5.5 11.5 4.5;circle:18.5 11.5 4.5;line:5.5 16 18.5 16
volume|sound speaker audio|polygon:11 5 6 9 2 9 2 15 6 15 11 19 11 5
volume-1|sound speaker audio low|polygon:11 5 6 9 2 9 2 15 6 15 11 19 11 5;path:M15.54 8.46a5 5 0 0 1 0 7.07
volume-2|sound speaker audio loud|polygon:11 5 6 9 2 9 2 15 6 15 11 19 11 5;path:M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07
volume-x|sound mute silent|polygon:11 5 6 9 2 9 2 15 6 15 11 19 11 5;line:23 9 17 15;line:17 9 23 15
watch|clock time wrist|circle:12 12 7;polyline:12 9 12 12 13.5 13.5;path:M16.51 17.35l-.35 3.83a2 2 0 0 1-2 1.82H9.83a2 2 0 0 1-2-1.82l-.35-3.83m.01-10.7l.35-3.83A2 2 0 0 1 9.83 1h4.35a2 2 0 0 1 2 1.82l.35 3.83
wifi|internet wireless network connection|path:M5 12.55a11 11 0 0 1 14.08 0;path:M1.42 9a16 16 0 0 1 21.16 0;path:M8.53 16.11a6 6 0 0 1 6.95 0;line:12 20 12.01 20
wifi-off|internet offline disconnected|line:1 1 23 23;path:M16.72 11.06A10.94 10.94 0 0 1 19 12.55;path:M5 12.55a10.94 10.94 0 0 1 5.17-2.39;path:M10.71 5.05A16 16 0 0 1 22.58 9;path:M1.42 9a15.91 15.91 0 0 1 4.7-2.88;path:M8.53 16.11a6 6 0 0 1 6.95 0;line:12 20 12.01 20
wind|weather air breeze|path:M9.59 4.59A2 2 0 1 1 11 8H2m10.59 11.41A2 2 0 1 0 14 16H2m15.73-8.27A2.5 2.5 0 1 1 19.5 12H2
x|close cancel delete remove cross|line:18 6 6 18;line:6 6 18 18
x-circle|close cancel error cross|circle:12 12 10;line:15 9 9 15;line:9 9 15 15
x-octagon|close stop error cross|polygon:7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2;line:15 9 9 15;line:9 9 15 15
x-square|close cancel cross|rect:3 3 18 18 2 2;line:9 9 15 15;line:15 9 9 15
zap|lightning flash electricity power bolt|polygon:13 2 3 14 12 14 11 22 21 10 12 10 13 2
zap-off|lightning flash off no power loadshedding|polyline:12.41 6.75 13 2 10.57 4.92;polyline:18.57 12.91 21 10 15.66 10;polyline:8 8 3 14 12 14 11 22 16 16;line:1 1 23 23
zoom-in|magnify enlarge search|circle:11 11 8;line:21 21 16.65 16.65;line:11 8 11 14;line:8 11 14 11
zoom-out|magnify shrink search|circle:11 11 8;line:21 21 16.65 16.65;line:8 11 14 11`;

  const KINDS = { path: 0, circle: 3, ellipse: 4, line: 4, polyline: -1, polygon: -1, rect: -2 };
  const NUM = /^-?(?:\d+\.?\d*|\.\d+)$/;

  /** One icon line read into { name, tags, shapes }; anything malformed is refused. */
  function readIcon(line) {
    const parts = line.split('|');
    if (parts.length !== 3 || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(parts[0])) L.fail(`Bad icon line: ${line.slice(0, 40)}`);
    const shapes = parts[2].split(';').map(s => {
      const k = s.indexOf(':');
      const kind = s.slice(0, k), body = s.slice(k + 1);
      if (k < 1 || !L.hasOwn(KINDS, kind)) L.fail(`Bad shape in icon ${parts[0]}.`);
      if (kind === 'path') { parsePath(body); return { kind, d: body }; }
      const n = body.split(' ');
      if (!n.every(x => NUM.test(x))) L.fail(`Bad number in icon ${parts[0]}.`);
      const want = KINDS[kind];
      if ((want > 0 && n.length !== want) || (want === -1 && (n.length < 4 || n.length % 2)) || (want === -2 && n.length !== 4 && n.length !== 6)) L.fail(`Wrong count of numbers in icon ${parts[0]}.`);
      return { kind, n: n.map(Number) };
    });
    return { name: parts[0], tags: parts[1].split(' ').filter(Boolean), shapes };
  }

  // ---- SVG path data: read and check it, and turn it into points (for the size check) ----
  const ARGS = { M: 2, L: 2, H: 1, V: 1, C: 6, S: 4, Q: 4, T: 2, A: 7, Z: 0 };

  /** Path commands as [{ cmd, args }] with absolute coordinates (lower case made absolute). Refuses bad syntax. */
  function parsePath(d) {
    const s = String(d);
    if (!/^[MmLlHhVvCcSsQqTtAaZz0-9.,\s-]+$/.test(s)) L.fail('Path data may only hold SVG path commands and numbers.');
    const out = [];
    let i = 0, x = 0, y = 0, sx = 0, sy = 0, cmd = '';
    const ws = () => { while (i < s.length && /[\s,]/.test(s[i])) i++; };
    const number = () => {
      ws();
      const m = /^-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/.exec(s.slice(i));
      if (!m) L.fail('Path data has a missing or bad number.');
      i += m[0].length;
      return Number(m[0]);
    };
    const flag = () => { ws(); const c = s[i]; if (c !== '0' && c !== '1') L.fail('Path data has a bad arc flag.'); i++; return c === '1' ? 1 : 0; };
    ws();
    if (!/[Mm]/.test(s[i] || '')) L.fail('Path data must start with M.');
    while (i < s.length) {
      ws();
      if (i >= s.length) break;
      if (/[A-Za-z]/.test(s[i])) { cmd = s[i]; i++; }
      else if (!cmd || /[Zz]/.test(cmd)) L.fail('Path data has numbers without a command.');
      const C = cmd.toUpperCase(), rel = cmd !== C;
      if (C === 'Z') { out.push({ cmd: 'Z', args: [] }); x = sx; y = sy; continue; }
      const a = [];
      for (let k = 0; k < ARGS[C]; k++) a.push(C === 'A' && (k === 3 || k === 4) ? flag() : number());
      if (rel) {
        if (C === 'H') a[0] += x; else if (C === 'V') a[0] += y;
        else if (C === 'A') { a[5] += x; a[6] += y; }
        else for (let k = 0; k < a.length; k += 2) { a[k] += x; a[k + 1] += y; }
      }
      out.push({ cmd: C, args: a });
      if (C === 'H') x = a[0]; else if (C === 'V') y = a[0]; else { x = a[a.length - 2]; y = a[a.length - 1]; }
      if (C === 'M') { sx = x; sy = y; cmd = rel ? 'l' : 'L'; } // numbers after M are line-tos
    }
    return out;
  }

  /** Points along a path (curves and arcs cut into short straight steps), as a list of polylines. */
  function pathPolylines(d) {
    const segs = parsePath(d), lines = [];
    let cur = null, x = 0, y = 0, sx = 0, sy = 0, cx = 0, cy = 0, qx = 0, qy = 0, prev = '';
    const STEPS = 16;
    const to = (px, py) => { cur.push([px, py]); x = px; y = py; };
    for (const { cmd, args: a } of segs) {
      if (cmd === 'M') { cur = [[a[0], a[1]]]; lines.push(cur); x = sx = a[0]; y = sy = a[1]; }
      else if (cmd === 'L') to(a[0], a[1]);
      else if (cmd === 'H') to(a[0], y);
      else if (cmd === 'V') to(x, a[0]);
      else if (cmd === 'Z') to(sx, sy);
      else if (cmd === 'C' || cmd === 'S') {
        const [x1, y1] = cmd === 'C' ? [a[0], a[1]] : (prev === 'C' || prev === 'S' ? [2 * x - cx, 2 * y - cy] : [x, y]);
        const b = cmd === 'C' ? a.slice(2) : a;
        const x0 = x, y0 = y;
        for (let k = 1; k <= STEPS; k++) {
          const t = k / STEPS, u = 1 - t;
          to(u * u * u * x0 + 3 * u * u * t * x1 + 3 * u * t * t * b[0] + t * t * t * b[2], u * u * u * y0 + 3 * u * u * t * y1 + 3 * u * t * t * b[1] + t * t * t * b[3]);
        }
        cx = b[0]; cy = b[1];
      } else if (cmd === 'Q' || cmd === 'T') {
        const [x1, y1] = cmd === 'Q' ? [a[0], a[1]] : (prev === 'Q' || prev === 'T' ? [2 * x - qx, 2 * y - qy] : [x, y]);
        const b = cmd === 'Q' ? a.slice(2) : a;
        const x0 = x, y0 = y;
        for (let k = 1; k <= STEPS; k++) { const t = k / STEPS, u = 1 - t; to(u * u * x0 + 2 * u * t * x1 + t * t * b[0], u * u * y0 + 2 * u * t * y1 + t * t * b[1]); }
        qx = x1; qy = y1;
      } else if (cmd === 'A') arcPoints(x, y, a, STEPS * 2).forEach(p => to(p[0], p[1]));
      prev = cmd;
    }
    return lines;
  }

  /** An SVG arc (SVG 1.1 appendix F.6.5: endpoint to centre form) as points, ending at its end point. */
  function arcPoints(x1, y1, a, steps) {
    let rx = Math.abs(a[0]), ry = Math.abs(a[1]);
    const phi = a[2] * Math.PI / 180, fa = a[3], fs = a[4], x2 = a[5], y2 = a[6];
    if (rx === 0 || ry === 0 || (x1 === x2 && y1 === y2)) return [[x2, y2]];
    const cp = Math.cos(phi), sp = Math.sin(phi);
    const dx = (x1 - x2) / 2, dy = (y1 - y2) / 2;
    const x1p = cp * dx + sp * dy, y1p = -sp * dx + cp * dy;
    const lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry);
    if (lam > 1) { rx *= Math.sqrt(lam); ry *= Math.sqrt(lam); }
    const num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p;
    const den = rx * rx * y1p * y1p + ry * ry * x1p * x1p;
    const co = (fa === fs ? -1 : 1) * Math.sqrt(Math.max(0, num / den));
    const cxp = co * rx * y1p / ry, cyp = -co * ry * x1p / rx;
    const ccx = cp * cxp - sp * cyp + (x1 + x2) / 2, ccy = sp * cxp + cp * cyp + (y1 + y2) / 2;
    const ang = (ux, uy, vx, vy) => Math.atan2(ux * vy - uy * vx, ux * vx + uy * vy);
    const t1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry);
    let dt = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry);
    if (!fs && dt > 0) dt -= 2 * Math.PI; else if (fs && dt < 0) dt += 2 * Math.PI;
    const pts = [];
    for (let k = 1; k <= steps; k++) {
      const t = t1 + dt * k / steps, ex = rx * Math.cos(t), ey = ry * Math.sin(t);
      pts.push(k === steps ? [x2, y2] : [cp * ex - sp * ey + ccx, sp * ex + cp * ey + ccy]);
    }
    return pts;
  }

  /** The polylines (closed ones repeat their first point) that draw one shape. */
  function shapePolylines(sh) {
    const n = sh.n;
    const ring = (cx, cy, rx, ry) => Array.from({ length: 65 }, (_, k) => [cx + rx * Math.cos(k * Math.PI / 32), cy + ry * Math.sin(k * Math.PI / 32)]);
    const pairs = () => { const p = []; for (let k = 0; k < n.length; k += 2) p.push([n[k], n[k + 1]]); return p; };
    switch (sh.kind) {
      case 'path': return pathPolylines(sh.d);
      case 'circle': return [ring(n[0], n[1], n[2], n[2])];
      case 'ellipse': return [ring(n[0], n[1], n[2], n[3])];
      case 'line': return [[[n[0], n[1]], [n[2], n[3]]]];
      case 'polyline': return [pairs()];
      case 'polygon': { const p = pairs(); return [p.concat([p[0]])]; }
      default: return [[[n[0], n[1]], [n[0] + n[2], n[1]], [n[0] + n[2], n[1] + n[3]], [n[0], n[1] + n[3]], [n[0], n[1]]]]; // rect (corners)
    }
  }

  /** Smallest and largest x and y the icon's shapes reach. */
  function bounds(icon) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const sh of icon.shapes) for (const line of shapePolylines(sh)) for (const [x, y] of line) {
      x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
    }
    return { x0, y0, x1, y1 };
  }

  const ICONS = DATA.trim().split('\n').map(readIcon);
  const BY_NAME = new Map(ICONS.map(ic => [ic.name, ic]));

  // ---- Search ----
  /**
   * Icons matching every word of the query in their name or search words, best first:
   * exact name, then names starting with the query, then names containing it, then matches by search word only.
   * An empty query lists every icon in name order.
   */
  function search(query) {
    const q = String(query === undefined || query === null ? '' : query).toLowerCase().trim().replace(/\s+/g, ' ');
    if (q.length > 60) L.fail('Keep the search under 60 characters.');
    if (!q) return ICONS.slice();
    const words = q.split(' ');
    const dashed = q.replace(/ /g, '-');
    const hit = (ic, w) => ic.name.includes(w) || ic.tags.some(t => t.startsWith(w));
    const scored = [];
    for (const ic of ICONS) {
      const ok = words.every(w => hit(ic, w) || (w.length > 3 && w.endsWith('s') && hit(ic, w.slice(0, -1))));
      if (!ok) continue;
      const rank = ic.name === dashed ? 0 : ic.name.startsWith(dashed) ? 1 : ic.name.includes(dashed) ? 2 : words.every(w => ic.name.includes(w)) ? 3 : 4;
      scored.push([rank, ic]);
    }
    scored.sort((a, b) => a[0] - b[0] || a[1].name.length - b[1].name.length || (a[1].name < b[1].name ? -1 : 1));
    return scored.map(s => s[1]);
  }

  // ---- SVG text ----
  const fmtNum = n => String(Math.round(n * 1000) / 1000);

  /** The icon's shapes as SVG elements, every value written from checked numbers or checked path data. */
  function shapeMarkup(sh) {
    const n = sh.n;
    switch (sh.kind) {
      case 'path': return `<path d="${sh.d}"/>`;
      case 'circle': return `<circle cx="${fmtNum(n[0])}" cy="${fmtNum(n[1])}" r="${fmtNum(n[2])}"/>`;
      case 'ellipse': return `<ellipse cx="${fmtNum(n[0])}" cy="${fmtNum(n[1])}" rx="${fmtNum(n[2])}" ry="${fmtNum(n[3])}"/>`;
      case 'line': return `<line x1="${fmtNum(n[0])}" y1="${fmtNum(n[1])}" x2="${fmtNum(n[2])}" y2="${fmtNum(n[3])}"/>`;
      case 'polyline': case 'polygon': return `<${sh.kind} points="${n.map(fmtNum).join(' ')}"/>`;
      default: return `<rect x="${fmtNum(n[0])}" y="${fmtNum(n[1])}" width="${fmtNum(n[2])}" height="${fmtNum(n[3])}"${n.length === 6 ? ` rx="${fmtNum(n[4])}" ry="${fmtNum(n[5])}"` : ''}/>`;
    }
  }

  /** A stand-alone SVG file for the icon. colour: '#rrggbb' or 'currentColor'. */
  function buildSvg(icon, size, stroke, colour) {
    if (colour !== 'currentColor' && !/^#[0-9a-f]{6}$/.test(colour)) L.fail('Choose the colour as a hex code like #1e293b.');
    const body = icon.shapes.map(shapeMarkup).join('');
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${fmtNum(size)}" height="${fmtNum(size)}" viewBox="0 0 24 24" fill="none" stroke="${colour}" stroke-width="${fmtNum(stroke)}" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;
  }

  /** Which icon of the matches to show: blank = the first, a number = that row, a name = that icon. */
  function pickIcon(matches, pick) {
    const p = String(pick === undefined || pick === null ? '' : pick).trim().toLowerCase();
    if (!p) return matches[0];
    if (/^\d+$/.test(p)) {
      const k = Number(p);
      if (k < 1 || k > matches.length) L.fail(`Choose a row number from 1 to ${matches.length}.`);
      return matches[k - 1];
    }
    const ic = BY_NAME.get(p.replace(/\s+/g, '-'));
    if (!ic) L.fail(`There is no icon called "${p.slice(0, 40)}". Type a row number or a name from the list.`);
    return ic;
  }

  const meta = {
    slug: 'icon-search-open-icons',
    name: 'Icon Search (open icons)',
    tagline: 'Search open-source icons and copy SVG',
    features: [
      `${ICONS.length} line icons from ${SET.name} ${SET.version} (${SET.licence} licence, by ${SET.author}), bundled so search works offline`,
      'Search by name or by everyday words (home, money, weather, delete…); several words narrow the search',
      'Size in pixels, stroke width and colour; SVG code to copy, SVG and PNG downloads',
      'SVG built from the icon\'s own shapes and checked numbers, never pasted in as raw HTML',
      'Option to write currentColor in the code so the icon takes the text colour of your page'
    ]
  };

  const spec = {
    inputs: [
      { id: 'query', label: 'Search icons', type: 'text', value: 'arrow', placeholder: 'e.g. arrow, money, delete', help: `Search ${ICONS.length} icons by name or by what they show. Leave blank to list them all.` },
      { id: 'pick', label: 'Icon to show (row number or name)', type: 'text', value: '', placeholder: '1', help: 'Blank shows the best match.' },
      { id: 'size', label: 'Size (pixels)', type: 'number', value: '48', help: 'Width and height of the SVG and PNG, 8 to 1024.' },
      { id: 'stroke', label: 'Stroke width (on the 24-unit grid)', type: 'number', value: '2', help: 'Feather\'s own is 2. From 0.5 to 4; it grows with the size.' },
      { id: 'colour', label: 'Colour', type: 'color', value: '#1e293b' },
      { id: 'current', label: 'Write currentColor in the SVG code (takes the page\'s text colour)', type: 'checkbox', value: false },
      { id: 'background', label: 'PNG background', type: 'select', value: 'none', options: [{ value: 'none', label: 'Transparent' }, { value: 'white', label: 'White' }] }
    ],
    compute(v) {
      const matches = search(v.query);
      if (!matches.length) L.fail(`No icon matches "${String(v.query).trim().slice(0, 40)}". Try a shorter or more common word, like arrow, user, file or chart.`);
      const icon = pickIcon(matches, v.pick);
      const size = L.num(v.size, 'Size', { min: 8, max: 1024 });
      if (!Number.isInteger(size)) L.fail('Size must be a whole number of pixels.');
      const stroke = L.num(v.stroke, 'Stroke width', { min: 0.5, max: 4 });
      const rgb = L.parseHexColor(v.colour === undefined || v.colour === '' ? '#1e293b' : v.colour, 'the colour');
      const hex = L.toHex(rgb);
      const bg = L.choice({ none: '', white: '#ffffff' }, v.background === undefined || v.background === '' ? 'none' : v.background, 'PNG background');
      const fileSvg = buildSvg(icon, size, stroke, hex);
      const code = v.current === true ? buildSvg(icon, size, stroke, 'currentColor') : fileSvg;
      const row = matches.indexOf(icon);
      return {
        svg: fileSvg,
        svgFilename: `${icon.name}.svg`,
        svgAlt: `${icon.name} icon`,
        rasterSvg: { svg: fileSvg, width: size, height: size, background: bg, filename: icon.name, alt: `${icon.name} icon as PNG` },
        items: [
          { label: 'Icon', value: `${icon.name}${row < 0 ? ' (picked by name)' : matches.length === 1 ? ' (the only match)' : ` (row ${row + 1} of ${matches.length} matches)`}` },
          { label: 'Matches', value: `${matches.length} of ${ICONS.length} icons` },
          { label: 'Size and stroke', value: `${size} × ${size} px, stroke ${fmtNum(stroke)} on a 24-unit grid (${fmtNum(stroke * size / 24)} px drawn)` },
          { label: 'Colour', value: v.current === true ? `${hex} in the files, currentColor in the code` : hex },
          { label: 'Search words', value: icon.tags.join(', ') }
        ],
        text: code,
        table: { caption: 'Matching icons', columns: ['Row', 'Name', 'Search words'], rows: matches.map((ic, k) => [k + 1, ic.name, ic.tags.join(', ')]), limit: 100 },
        note: `Icons: ${SET.name} ${SET.version} by ${SET.author}, ${SET.licence} licence (keep the copyright and licence notice when you ship them; see LICENSE-feather.txt). ${ICONS.length} of Feather's icons are bundled; brand logos are left out. Use the row number or the name above to show another match.`
      };
    }
  };

  return { meta, spec, ICONS, SET, search, buildSvg, pickIcon, parsePath, pathPolylines, shapePolylines, bounds, readIcon };
});
