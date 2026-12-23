/* H1G Steam ranking widget - reads GitHub Pages JSON, no MediaWiki API calls. */
(function () {
  'use strict';
  var SOURCE = 'https://h1g-company.github.io/h1g-steam-players/rankings/latest.json';
  var MODES = [
    ['current', '現在の人口'],
    ['24h', '24時間急上昇'],
    ['7d', '7日間急上昇'],
    ['30d', '30日間急上昇']
  ];
  var styleId = 'h1g-steam-ranking-css';
  if (!document.getElementById(styleId)) {
    var style = document.createElement('style');
    style.id = styleId;
    style.textContent = '.h1g-steam-ranking{font-size:14px;max-width:100%;margin:12px 0;color:inherit}.h1g-sr-tabs{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}.h1g-sr-tabs button,.h1g-sr-more{border:1px solid #c7cdd4;border-radius:6px;background:transparent;color:inherit;padding:7px 11px;cursor:pointer}.h1g-sr-tabs button[aria-selected="true"]{background:#e7f0fc;border-color:#729bcb;color:#193c67;font-weight:bold}.h1g-sr-table{width:100%;border-collapse:collapse}.h1g-sr-table th,.h1g-sr-table td{border-bottom:1px solid #ddd;padding:9px 6px;text-align:left}.h1g-sr-table th:nth-child(n+3),.h1g-sr-table td:nth-child(n+3){text-align:right;white-space:nowrap}.h1g-sr-table td:first-child{width:40px;font-weight:bold}.h1g-sr-table a{overflow-wrap:anywhere}.h1g-sr-positive{color:#13834a}.h1g-sr-negative{color:#b12c2c}.h1g-sr-meta{color:#777;font-size:12px;margin-top:8px}.h1g-sr-more{margin-top:12px}.h1g-sr-empty{padding:18px 0;color:#777}@media(max-width:560px){.h1g-sr-table th,.h1g-sr-table td{padding:8px 3px;font-size:12px}.h1g-sr-table--change th:last-child,.h1g-sr-table--change td:last-child{display:none}}';
    style.textContent += '.h1g-sr-game{display:flex;align-items:center;gap:10px}.h1g-sr-logo{width:60px;height:60px;object-fit:contain;flex:none;border-radius:4px}@media(max-width:560px){.h1g-sr-logo{width:44px;height:44px}.h1g-sr-game{gap:6px}}';
    document.head.appendChild(style);
  }

  function text(node, value) { node.textContent = String(value); return node; }
  function el(tag, cls, value) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (value !== undefined) text(node, value);
    return node;
  }
  function number(value) { return Number(value).toLocaleString('ja-JP'); }
  function wikiUrl(slug) { return 'https://h1g.jp/' + encodeURIComponent(String(slug)) + '/'; }
  function init(root) {
    if (root.dataset.initialized === '1') return;
    root.dataset.initialized = '1';
    var mode = MODES.some(function (m) { return m[0] === root.dataset.mode; }) ? root.dataset.mode : 'current';
    var limit = Math.max(1, Math.min(100, parseInt(root.dataset.limit, 10) || 20));
    var shown = limit;
    var data = null;
    var metadata = Object.create(null);
    var tabs = el('div', 'h1g-sr-tabs');
    var body = el('div', 'h1g-sr-body', 'ランキングを読み込み中…');
    var more = el('button', 'h1g-sr-more', 'さらに表示');
    more.type = 'button';
    more.hidden = true;
    var meta = el('div', 'h1g-sr-meta');
    root.appendChild(tabs); root.appendChild(body); root.appendChild(more); root.appendChild(meta);

    function draw() {
      tabs.replaceChildren();
      MODES.forEach(function (m) {
        var button = el('button', '', m[1]);
        button.type = 'button';
        button.setAttribute('aria-selected', String(mode === m[0]));
        button.addEventListener('click', function () { mode = m[0]; shown = limit; draw(); });
        tabs.appendChild(button);
      });
      body.replaceChildren();
      if (!data) return;
      var rows = (data.rankings && data.rankings[mode]) || [];
      if (!rows.length) {
        body.appendChild(el('p', 'h1g-sr-empty', '比較用の履歴がまだありません。データの蓄積後に表示されます。'));
        more.hidden = true;
        return;
      }
      var table = el('table', mode === 'current' ? 'h1g-sr-table' : 'h1g-sr-table h1g-sr-table--change');
      var head = el('thead'), hr = el('tr');
      ['順位', 'ゲーム（Wiki）', '同時接続人数'].concat(mode === 'current' ? [] : ['増加人数', '増減率']).forEach(function (name) {
        hr.appendChild(el('th', '', name));
      });
      head.appendChild(hr); table.appendChild(head);
      var tbody = el('tbody');
      rows.slice(0, shown).forEach(function (item, i) {
        var tr = el('tr');
        tr.appendChild(el('td', '', i + 1));
        var name = el('td');
        var info = Object.prototype.hasOwnProperty.call(metadata, item.wiki) ? metadata[item.wiki] : {};
        var link = el('a', 'h1g-sr-game');
        if (info.image && (info.image.startsWith('https://da9v1g7imu10q.cloudfront.net/images/') || info.image.startsWith('https://images.h1g.jp/images/'))) {
          var img = el('img', 'h1g-sr-logo');
          img.src = info.image; img.alt = ''; img.loading = 'lazy'; img.decoding = 'async';
          img.addEventListener('error', function () { img.remove(); });
          link.appendChild(img);
        }
        link.appendChild(el('span', '', info.title || item.title || item.wiki || item.appid));
        link.href = wikiUrl(item.wiki);
        name.appendChild(link);
        tr.appendChild(name);
        tr.appendChild(el('td', '', number(item.players) + '人'));
        if (mode !== 'current') {
          var change = Number(item.change);
          tr.appendChild(el('td', change > 0 ? 'h1g-sr-positive' : change < 0 ? 'h1g-sr-negative' : '', (change > 0 ? '+' : '') + number(change) + '人'));
          var pct = item.change_percent;
          tr.appendChild(el('td', change > 0 ? 'h1g-sr-positive' : change < 0 ? 'h1g-sr-negative' : '', pct === null || pct === undefined ? '—' : (pct > 0 ? '+' : '') + number(pct) + '%'));
        }
        tbody.appendChild(tr);
      });
      table.appendChild(tbody); body.appendChild(table);
      more.hidden = shown >= rows.length;
      meta.textContent = '対象：登録済みSteamタイトル / 最終生成：' + new Date(data.generated_at).toLocaleString('ja-JP', {timeZone:'Asia/Tokyo'}) + '（日本時間）';
    }
    more.addEventListener('click', function () { shown = Math.min(100, shown + limit); draw(); });
    fetch(SOURCE, {cache:'no-cache'}).then(function (response) {
      if (!response.ok) throw new Error('HTTP ' + response.status);
      return response.json();
    }).then(function (json) {
      data = json;
      return fetch('https://h1g-company.github.io/h1g-steam-players/wiki-metadata.json').then(function (r) { if (!r.ok) throw new Error('metadata'); return r.json(); }).then(function (m) { metadata = m; }).catch(function () {});
    }).then(draw).catch(function () {
      body.textContent = 'ランキングを取得できませんでした。時間をおいて再読み込みしてください。';
      tabs.replaceChildren();
    });
  }
  function boot() { document.querySelectorAll('.h1g-steam-ranking').forEach(init); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
