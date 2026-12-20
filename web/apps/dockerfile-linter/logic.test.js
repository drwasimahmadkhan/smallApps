const test = require('node:test');
const assert = require('node:assert/strict');
const { lint, parse, spec } = require('./logic.js');
const rules = (text, o) => lint(text, o).issues.map(i => `${i.line}:${i.rule}`);

test('the sample Dockerfile: every problem found by hand, on the right line', () => {
  const d = {}; spec.inputs.forEach(i => { d[i.id] = i.value; });
  // 1 latest tag, 2 MAINTAINER, 3 relative WORKDIR, 4 update alone, 5 RUN after RUN + no -y + recommends + unpinned + lists,
  // 7 pip cache + unpinned, 9 shell-form CMD, and no USER at all.
  assert.deepEqual(rules(d.dockerfile).sort(), ['1:DL3007', '2:DL4000', '3:DL3000', '4:SA-APTUPDATE', '5:DL3008', '5:DL3009', '5:DL3014', '5:DL3015', '5:DL3059',
    '7:DL3013', '7:DL3042', '9:DL3025', '9:SA-NOUSER'].sort());
  const r = spec.compute(d);
  assert.equal(r.items[0].value, '2 error(s), 7 warning(s)');
  assert.equal(r.items[3].value, '4');
  assert.equal(spec.compute({ ...d, level: 'error' }).table.rows.length, 2);
});

test('a clean multi-stage Dockerfile passes', () => {
  const good = [
    'FROM node:20-alpine AS build',
    'WORKDIR /src',
    'COPY package.json package-lock.json ./',
    'RUN npm ci',
    'COPY . .',
    'FROM nginx:1.27-alpine',
    'COPY --from=build /src/dist /usr/share/nginx/html',
    'RUN apk add --no-cache curl=8.5.0-r0 \\',
    '    && adduser -D web',
    'USER web',
    'EXPOSE 8080',
    'CMD ["nginx", "-g", "daemon off;"]'].join('\n');
  const r = lint(good);
  assert.deepEqual(r.issues, []);
  assert.deepEqual(r.stages, ['node:20-alpine AS build', 'nginx:1.27-alpine']);
});

test('continuation lines, comments and heredocs are read as one instruction', () => {
  const p = parse('FROM debian:12\n# comment\nRUN apt-get update \\\n  # inner comment\n  && apt-get install -y --no-install-recommends curl=7.88 \\\n  && rm -rf /var/lib/apt/lists/*\nRUN <<EOF\nFOO bar\nEOF\nUSER app').instructions;
  assert.deepEqual(p.map(i => i.name + '@' + i.line), ['FROM@1', 'RUN@3', 'RUN@7', 'USER@10']);
  assert.deepEqual(rules('FROM debian:12\nRUN apt-get update \\\n  && apt-get install -y --no-install-recommends curl=7.88 \\\n  && rm -rf /var/lib/apt/lists/*\nUSER app'), []);
});

test('base images: untagged, latest, digest, scratch and earlier stages', () => {
  assert.deepEqual(rules('FROM ubuntu\nUSER a'), ['1:DL3006']);
  assert.deepEqual(rules('FROM registry.local:5000/team/app\nUSER a'), ['1:DL3006']); // the :5000 is a port, not a tag
  assert.deepEqual(rules('FROM ubuntu@sha256:abc\nUSER a'), []);
  assert.deepEqual(rules('FROM golang:1.22 AS b\nFROM b\nUSER a\nFROM scratch\nCOPY --from=b /x /x'), []);
  assert.deepEqual(rules('FROM golang:1.22 as b\nUSER a'), ['1:FromAsCasing']);
});

test('more rules: sudo, cd, pipes, ports, COPY, ADD, secrets, root, JSON quotes', () => {
  const t = [
    'FROM alpine:3.20',          // 1
    'RUN sudo apk add curl',     // 2 sudo, no --no-cache, unpinned
    'RUN cd /tmp && wget -qO- https://x.example | sh', // 3 cd, pipe without pipefail, RUN after RUN
    'EXPOSE 80 70000/tcp',       // 4 bad port
    'COPY a.txt b.txt /dest',    // 5 needs trailing /
    'ADD src/ /app/',            // 6 ADD for local files
    'COPY --from=builder /a /b', // 7 no such stage
    'ENV API_KEY=abc123',        // 8 secret
    "CMD ['node', 'app.js']",   // 9 single quotes are not JSON
    'USER root'].join('\n');     // 10 last user root
  assert.deepEqual(rules(t), ['2:DL3004', '2:DL3019', '2:DL3018', '3:DL3059', '3:DL3003', '3:DL4006', '4:DL3011', '5:DL3021', '6:DL3020', '7:DL3022', '8:SecretsUsedInArgOrEnv', '9:SA-JSONQUOTES', '10:DL3002']);
  assert.deepEqual(rules('FROM a:1\nSHELL ["/bin/bash", "-o", "pipefail", "-c"]\nRUN curl x | tar x\nUSER u'), []);
});

test('ignoring rules here or with a hadolint comment', () => {
  assert.deepEqual(rules('FROM ubuntu\nUSER a', { ignore: ['dl3006'] }), []);
  assert.deepEqual(rules('FROM a:1\n# hadolint ignore=DL3008,DL3015\nRUN apt-get install -y curl && rm -rf /var/lib/apt/lists/*\nUSER u'), []);
  assert.deepEqual(rules('FROM a:1', { warnRoot: false }), []);
});

test('refuses empty or unknown input with a friendly message', () => {
  assert.throws(() => lint('   '), /Paste a Dockerfile/);
  assert.throws(() => lint('# only a comment'), /No instructions/);
  assert.throws(() => spec.compute({ dockerfile: 'FROM a:1', level: 'all', ignore: 'DL9999', warnRoot: true }), /not a rule/);
  assert.deepEqual(rules('RUN echo hi\nFORM ubuntu'), ['1:SA-FROMFIRST', '2:SA-UNKNOWN']);
});

test('secret-looking names follow Docker\'s word list, not any substring', () => {
  assert.deepEqual(rules('FROM a:1\nARG NPM_TOKEN\nENV DB_PASSWORD=x PASSENGER_ENV=prod PUBLIC_KEY=y\nUSER u'), ['2:SecretsUsedInArgOrEnv', '3:SecretsUsedInArgOrEnv']);
  assert.deepEqual(rules('FROM a:1\nENV NODE_ENV production\nUSER u'), ['2:LegacyKeyValueFormat']);
});
