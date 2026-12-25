(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'port-number-reference', name: 'Port Number Reference', tagline: 'Common network ports and their services',
    features: ['About 110 well-known ports: web, mail, databases, remote access, VPN, Windows, dev tools, routers, games', 'Search by number, range (8000-8100) or name (postgres, vpn, mail)',
      'Filter by TCP or UDP and by category', 'Says whether any port is a system, registered or dynamic port', 'Notes on which ports are unsafe to expose to the internet'] };

  const CATS = { web: 'Web', mail: 'Email', file: 'File transfer and storage', remote: 'Remote access', database: 'Databases and caches', network: 'Network services',
    security: 'Directory and sign-in', vpn: 'VPN', windows: 'Windows networking', printing: 'Printing', media: 'Voice, video and streaming', messaging: 'Chat and message queues',
    iot: 'IoT', dev: 'Developer tools and servers', games: 'Games' };
  // [port, protocol, service, category, note]. "Convention" marks a popular default that IANA has not assigned.
  const PORTS = [
    [20, 'TCP', 'FTP data', 'file', 'Data channel for active-mode FTP.'],
    [21, 'TCP', 'FTP control', 'file', 'Sends passwords in plain text; prefer SFTP (22) or FTPS.'],
    [22, 'TCP', 'SSH', 'remote', 'Also carries SCP and SFTP file transfers.'],
    [23, 'TCP', 'Telnet', 'remote', 'Unencrypted; avoid, use SSH.'],
    [25, 'TCP', 'SMTP', 'mail', 'Server-to-server mail relay; many ISPs block it for home connections.'],
    [53, 'TCP/UDP', 'DNS', 'network', 'UDP for most lookups, TCP for large answers and zone transfers.'],
    [67, 'UDP', 'DHCP server', 'network', 'Hands out IP addresses.'],
    [68, 'UDP', 'DHCP client', 'network', ''],
    [69, 'UDP', 'TFTP', 'file', 'Network boot and device firmware; no login.'],
    [80, 'TCP', 'HTTP', 'web', 'Unencrypted web.'],
    [88, 'TCP/UDP', 'Kerberos', 'security', 'Active Directory sign-in.'],
    [110, 'TCP', 'POP3', 'mail', 'Plain text; use 995.'],
    [119, 'TCP', 'NNTP', 'messaging', 'Usenet news.'],
    [123, 'UDP', 'NTP', 'network', 'Clock synchronisation.'],
    [135, 'TCP', 'Microsoft RPC endpoint mapper', 'windows', 'Do not expose to the internet.'],
    [137, 'UDP', 'NetBIOS name service', 'windows', ''],
    [138, 'UDP', 'NetBIOS datagram service', 'windows', ''],
    [139, 'TCP', 'NetBIOS session service', 'windows', 'Old Windows file sharing.'],
    [143, 'TCP', 'IMAP', 'mail', 'Use 993 for encrypted IMAP.'],
    [161, 'UDP', 'SNMP', 'network', 'Device monitoring.'],
    [162, 'UDP', 'SNMP trap', 'network', 'Alerts sent by devices.'],
    [179, 'TCP', 'BGP', 'network', 'Routing between ISPs and large networks.'],
    [194, 'TCP', 'IRC (official port)', 'messaging', 'Most IRC servers use 6667 or 6697 instead.'],
    [389, 'TCP/UDP', 'LDAP', 'security', 'Directory lookups, including Active Directory.'],
    [443, 'TCP', 'HTTPS', 'web', 'Encrypted web (HTTP/1.1 and HTTP/2).'],
    [443, 'UDP', 'HTTP/3 (QUIC)', 'web', 'Newer encrypted web over UDP.'],
    [445, 'TCP', 'SMB', 'windows', 'Windows file sharing; never expose to the internet.'],
    [465, 'TCP', 'SMTP submission over TLS', 'mail', 'Email apps sending mail with TLS from the start (RFC 8314).'],
    [500, 'UDP', 'IKE (IPsec)', 'vpn', 'Sets up IPsec VPN tunnels.'],
    [514, 'UDP', 'Syslog', 'network', 'Log messages from devices.'],
    [515, 'TCP', 'LPD printing', 'printing', 'Older network printing.'],
    [554, 'TCP/UDP', 'RTSP', 'media', 'Streams from IP cameras and DVRs.'],
    [587, 'TCP', 'SMTP submission', 'mail', 'Email apps sending mail, upgraded with STARTTLS.'],
    [631, 'TCP', 'IPP printing (CUPS)', 'printing', 'Modern network printing.'],
    [636, 'TCP', 'LDAPS', 'security', 'LDAP over TLS.'],
    [853, 'TCP', 'DNS over TLS', 'network', 'Private DNS (Android "Private DNS" uses this).'],
    [853, 'UDP', 'DNS over QUIC', 'network', ''],
    [873, 'TCP', 'rsync', 'file', 'rsync daemon (rsync over SSH uses 22).'],
    [989, 'TCP', 'FTPS data', 'file', 'FTP over TLS, data channel.'],
    [990, 'TCP', 'FTPS control', 'file', 'FTP over TLS, control channel.'],
    [993, 'TCP', 'IMAPS', 'mail', 'IMAP over TLS.'],
    [995, 'TCP', 'POP3S', 'mail', 'POP3 over TLS.'],
    [1080, 'TCP', 'SOCKS proxy', 'network', ''],
    [1194, 'UDP', 'OpenVPN', 'vpn', 'Default port; OpenVPN can also run on TCP.'],
    [1433, 'TCP', 'Microsoft SQL Server', 'database', ''],
    [1434, 'UDP', 'SQL Server Browser', 'database', 'Finds named SQL Server instances.'],
    [1521, 'TCP', 'Oracle Database listener', 'database', ''],
    [1701, 'UDP', 'L2TP', 'vpn', 'Usually paired with IPsec (500, 4500).'],
    [1723, 'TCP', 'PPTP', 'vpn', 'Old VPN with weak security; avoid.'],
    [1812, 'UDP', 'RADIUS authentication', 'security', 'Wi-Fi and VPN logins against a central server.'],
    [1813, 'UDP', 'RADIUS accounting', 'security', ''],
    [1883, 'TCP', 'MQTT', 'iot', 'Sensors and smart devices; unencrypted.'],
    [1900, 'UDP', 'SSDP / UPnP discovery', 'network', 'Finds devices on the LAN; keep off the internet.'],
    [2049, 'TCP/UDP', 'NFS', 'file', 'Network file system.'],
    [2181, 'TCP', 'ZooKeeper', 'dev', ''],
    [2375, 'TCP', 'Docker API (no TLS)', 'dev', 'Never expose: anyone who reaches it controls the host.'],
    [2376, 'TCP', 'Docker API over TLS', 'dev', ''],
    [2379, 'TCP', 'etcd client', 'dev', 'Kubernetes cluster store.'],
    [2380, 'TCP', 'etcd peer', 'dev', ''],
    [3000, 'TCP', 'Dev servers (Node.js, React), Grafana', 'dev', 'Convention, not an IANA assignment.'],
    [3128, 'TCP', 'Squid proxy', 'network', ''],
    [3260, 'TCP', 'iSCSI', 'file', 'Network block storage.'],
    [3306, 'TCP', 'MySQL / MariaDB', 'database', ''],
    [3389, 'TCP/UDP', 'Remote Desktop (RDP)', 'remote', 'A common attack target; put it behind a VPN.'],
    [3478, 'TCP/UDP', 'STUN / TURN', 'media', 'Helps WebRTC calls get through NAT.'],
    [4200, 'TCP', 'Angular dev server', 'dev', 'Convention, not an IANA assignment.'],
    [4369, 'TCP', 'Erlang port mapper (EPMD)', 'dev', 'Used by RabbitMQ clustering.'],
    [4500, 'UDP', 'IPsec NAT traversal', 'vpn', ''],
    [5000, 'TCP', 'Flask dev server; macOS AirPlay Receiver', 'dev', 'Convention for Flask; recent macOS also listens here.'],
    [5060, 'TCP/UDP', 'SIP', 'media', 'VoIP call signalling.'],
    [5061, 'TCP', 'SIP over TLS', 'media', ''],
    [5173, 'TCP', 'Vite dev server', 'dev', 'Convention, not an IANA assignment.'],
    [5222, 'TCP', 'XMPP client', 'messaging', ''],
    [5269, 'TCP', 'XMPP server to server', 'messaging', ''],
    [5353, 'UDP', 'mDNS (Bonjour)', 'network', 'Finds printers and devices by name on the LAN.'],
    [5432, 'TCP', 'PostgreSQL', 'database', ''],
    [5601, 'TCP', 'Kibana', 'dev', ''],
    [5672, 'TCP', 'AMQP (RabbitMQ)', 'messaging', ''],
    [5900, 'TCP', 'VNC', 'remote', 'Display :0; 5901 is display :1 and so on.'],
    [5938, 'TCP/UDP', 'TeamViewer', 'remote', ''],
    [5985, 'TCP', 'WinRM over HTTP', 'remote', 'PowerShell remoting.'],
    [5986, 'TCP', 'WinRM over HTTPS', 'remote', ''],
    [6379, 'TCP', 'Redis', 'database', 'Keep off the internet; old setups had no password.'],
    [6443, 'TCP', 'Kubernetes API server', 'dev', ''],
    [6667, 'TCP', 'IRC', 'messaging', ''],
    [6697, 'TCP', 'IRC over TLS', 'messaging', ''],
    [8000, 'TCP', 'HTTP alternate; Django and python -m http.server', 'web', 'Convention for these dev servers.'],
    [8080, 'TCP', 'HTTP alternate; proxies, Tomcat, Jenkins', 'web', ''],
    [8086, 'TCP', 'InfluxDB HTTP API', 'database', ''],
    [8291, 'TCP', 'MikroTik Winbox', 'remote', 'Router management; common on ISP and office routers. Restrict it.'],
    [8443, 'TCP', 'HTTPS alternate', 'web', ''],
    [8728, 'TCP', 'MikroTik RouterOS API', 'remote', ''],
    [8729, 'TCP', 'MikroTik RouterOS API over TLS', 'remote', ''],
    [8883, 'TCP', 'MQTT over TLS', 'iot', ''],
    [9090, 'TCP', 'Prometheus', 'dev', 'Convention, not an IANA assignment.'],
    [9092, 'TCP', 'Apache Kafka', 'messaging', ''],
    [9200, 'TCP', 'Elasticsearch HTTP', 'database', ''],
    [9300, 'TCP', 'Elasticsearch node transport', 'database', ''],
    [9418, 'TCP', 'Git protocol (git://)', 'dev', 'Read-only, unauthenticated.'],
    [10050, 'TCP', 'Zabbix agent', 'network', ''],
    [10051, 'TCP', 'Zabbix server', 'network', ''],
    [10250, 'TCP', 'Kubernetes kubelet API', 'dev', ''],
    [11211, 'TCP/UDP', 'Memcached', 'database', 'Its UDP port was abused for huge DDoS attacks; keep it private.'],
    [15672, 'TCP', 'RabbitMQ management web UI', 'messaging', ''],
    [19132, 'UDP', 'Minecraft Bedrock Edition', 'games', ''],
    [25565, 'TCP', 'Minecraft Java Edition', 'games', ''],
    [27015, 'TCP/UDP', 'Steam / Source game servers', 'games', ''],
    [27017, 'TCP', 'MongoDB', 'database', 'Keep off the internet.'],
    [51820, 'UDP', 'WireGuard', 'vpn', 'Common default, not an IANA assignment.']
  ];

  /** IANA port ranges (RFC 6335). */
  function portClass(p) {
    if (p <= 1023) return 'System (well-known) port, 0-1023: on Linux and macOS only root can listen on it';
    if (p <= 49151) return 'Registered (user) port, 1024-49151';
    return 'Dynamic (private) port, 49152-65535: used for temporary outgoing connections, not assigned to services';
  }

  /** The kind of ports in a range, naming each kind it runs through. */
  function rangeClass(a, b) {
    const kinds = [['system ports (0-1023)', 0, 1023], ['registered ports (1024-49151)', 1024, 49151], ['dynamic ports (49152-65535)', 49152, 65535]]
      .filter(([, from, to]) => a <= to && b >= from).map(k => k[0]);
    if (kinds.length === 1) return portClass(a).split(':')[0];
    return `Starts in the ${kinds[0]} and runs into ${kinds.slice(1).join(' and ')}`;
  }

  function port(s, label) {
    if (!/^\d{1,5}$/.test(s)) L.fail(`${label} "${s}" is not a port number.`);
    return L.num(s, label, { integer: true, min: 0, max: 65535 });
  }

  /** Parse the search box: a port, a range "a-b" or words. */
  function parseQuery(q) {
    const s = String(q || '').trim();
    if (!s) return { kind: 'all' };
    const r = /^(\d+)\s*(?:-|–|to)\s*(\d+)$/i.exec(s);
    if (r) {
      const a = port(r[1], 'Start port'), b = port(r[2], 'End port');
      if (b < a) L.fail('The end of the range must be at least the start, like 8000-8100.');
      return { kind: 'range', a, b };
    }
    if (/^\d+$/.test(s)) return { kind: 'port', p: port(s, 'Port') };
    if (/^[-+]?\d/.test(s)) L.fail(`"${s}" is not a port number. Ports are whole numbers from 0 to 65535.`);
    if (s.length > 60) L.fail('Search for a shorter word, like postgres or vpn.');
    return { kind: 'text', words: s.toLowerCase().split(/\s+/) };
  }

  function search(q, proto, cat) {
    if (!['any', 'TCP', 'UDP'].includes(proto)) L.fail('Choose TCP, UDP or any protocol.');
    if (cat !== 'all' && !CATS[cat]) L.fail('Choose a category.');
    const query = parseQuery(q);
    return {
      query,
      rows: PORTS.filter(([p, pr, svc, c, note]) => {
        if (proto !== 'any' && !pr.split('/').includes(proto)) return false;
        if (cat !== 'all' && c !== cat) return false;
        if (query.kind === 'port') return p === query.p;
        if (query.kind === 'range') return p >= query.a && p <= query.b;
        if (query.kind === 'text') { const hay = (p + ' ' + svc + ' ' + CATS[c] + ' ' + note).toLowerCase(); return query.words.every(w => hay.includes(w)); }
        return true;
      })
    };
  }

  const spec = {
    inputs: [
      { id: 'q', label: 'Port, range or service', type: 'text', value: '5432', placeholder: 'e.g. 443, 8000-8100, postgres, vpn' },
      { id: 'proto', label: 'Protocol', type: 'select', value: 'any', options: [{ value: 'any', label: 'TCP or UDP' }, { value: 'TCP', label: 'TCP' }, { value: 'UDP', label: 'UDP' }] },
      { id: 'cat', label: 'Category', type: 'select', value: 'all', options: [{ value: 'all', label: 'All categories' }].concat(Object.keys(CATS).map(k => ({ value: k, label: CATS[k] }))) }
    ],
    compute(v) {
      const { query, rows } = search(v.q, v.proto, v.cat);
      const items = [{ label: 'Matches', value: rows.length ? `${rows.length} of ${PORTS.length} listed ports` : 'none in this list' }];
      if (query.kind === 'port') {
        items.unshift({ label: `Port ${query.p}`, value: rows.length ? rows.map(r => `${r[2]} (${r[1]})`).join('; ') : 'not in this list of common ports' });
        items.push({ label: 'Port range', value: portClass(query.p) });
        items.push({ label: 'Check it is open (Linux)', value: `ss -tulpn | grep :${query.p}` });
      } else if (query.kind === 'range') {
        items.push({ label: 'Range size', value: `${query.b - query.a + 1} ports` });
        items.push({ label: 'Range type', value: rangeClass(query.a, query.b) });
      } else {
        items.push({ label: 'Port ranges', value: 'System 0-1023, registered 1024-49151, dynamic 49152-65535' });
        items.push({ label: 'Tip', value: 'Type a number to see its range and how to check it' });
      }
      return {
        items,
        table: { columns: ['Port', 'Protocol', 'Service', 'Category', 'Notes'], rows: rows.map(r => [r[0], r[1], r[2], CATS[r[3]], r[4]]) },
        note: 'A service can be moved to any port, and any program can listen on these numbers; this list shows the usual defaults. Assignments follow the IANA registry, except where a note says "convention".'
      };
    }
  };
  return { meta, spec, search, parseQuery, portClass, PORTS };
});
