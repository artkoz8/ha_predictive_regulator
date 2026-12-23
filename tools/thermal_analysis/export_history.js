// Export Home Assistant history for the thermal analysis (read-only).
//
// How to use:
//   1. Open your Home Assistant in the browser and log in (any dashboard page).
//   2. Replace the CONFIG object below with the "export" object from analysis_config.json
//      (same keys). Entity ids are not stored in this file on purpose.
//   3. Open the developer tools console (F12 -> Console), paste the whole file, press Enter.
//   4. The browser saves CONFIG.file_name (gzip). Put it into the analysis data directory and
//      set files.history in analysis_config.json to its name.
//
// What it sends over the existing, already authenticated frontend WebSocket connection:
//   - history/history_during_period      (state history; read-only)
//   - recorder/statistics_during_period  (hourly long-term statistics; read-only)
// Nothing is written to Home Assistant and no token is created or read.
//
// Output format (one record per line, the format read by common.load_history):
//   entity_id|epoch_utc|state                          for CONFIG.state_entities
//   entity_id|epoch_utc|state|a1,a2,...                for CONFIG.attribute_entities, the
//                                                      attributes in CONFIG.attributes order,
//                                                      empty field = attribute missing
//   STAT:statistic_id|epoch_utc_hour_start|mean,min,max  for CONFIG.statistic_ids
// epoch_utc is whole seconds (rounded down); statistics are rounded to
// CONFIG.statistics_round_decimals decimals.

const CONFIG = {
  start: '2026-01-01T00:00:00Z',          // start of the state history (UTC)
  end: null,                              // null = now
  statistics_start: '2026-01-01T00:00:00Z',
  state_entities: ['sensor.example_temperature', 'switch.example_valve'],
  attribute_entities: ['climate.example_zone', 'weather.example_home'],
  attributes: ['temperature', 'current_temperature', 'hvac_action', 'cloud_coverage', 'wind_speed', 'humidity'],
  statistic_ids: ['sensor.example_temperature'],
  statistics_round_decimals: 3,
  file_name: 'historia_ha.txt.gz',
};

(async () => {
  const root = document.querySelector('home-assistant');
  const conn = root && root.hass && root.hass.connection;
  if (!conn) throw new Error('No Home Assistant connection on this page: open a Home Assistant dashboard first.');

  const startIso = new Date(CONFIG.start).toISOString();
  const endIso = (CONFIG.end ? new Date(CONFIG.end) : new Date()).toISOString();
  const epoch = (row) => {
    // compressed history rows: lu = last updated (seconds, float); lc only when different
    const t = row.lu !== undefined ? row.lu : row.last_updated;
    return Math.floor(typeof t === 'number' ? t : Date.parse(t) / 1000);
  };
  const text = (v) => (v === null || v === undefined ? '' : String(v));
  const lines = [];

  // 1) plain state history (no attributes)
  if (CONFIG.state_entities.length) {
    const res = await conn.sendMessagePromise({
      type: 'history/history_during_period',
      start_time: startIso,
      end_time: endIso,
      entity_ids: CONFIG.state_entities,
      minimal_response: true,
      no_attributes: true,
      significant_changes_only: false,
      include_start_time_state: true,
    });
    for (const id of CONFIG.state_entities) {
      for (const row of res[id] || []) {
        lines.push(`${id}|${epoch(row)}|${text(row.s !== undefined ? row.s : row.state)}`);
      }
    }
  }

  // 2) state history with selected attributes
  if (CONFIG.attribute_entities.length) {
    const res = await conn.sendMessagePromise({
      type: 'history/history_during_period',
      start_time: startIso,
      end_time: endIso,
      entity_ids: CONFIG.attribute_entities,
      minimal_response: false,
      no_attributes: false,
      significant_changes_only: false,
      include_start_time_state: true,
    });
    for (const id of CONFIG.attribute_entities) {
      let last = {};
      for (const row of res[id] || []) {
        // keep the previous attributes when a row carries none (unchanged attributes)
        if (row.a !== undefined) last = row.a || {};
        else if (row.attributes !== undefined) last = row.attributes || {};
        const attrs = CONFIG.attributes.map((k) => text(last[k])).join(',');
        lines.push(`${id}|${epoch(row)}|${text(row.s !== undefined ? row.s : row.state)}|${attrs}`);
      }
    }
  }

  // 3) hourly long-term statistics
  if (CONFIG.statistic_ids.length) {
    const res = await conn.sendMessagePromise({
      type: 'recorder/statistics_during_period',
      start_time: new Date(CONFIG.statistics_start).toISOString(),
      end_time: endIso,
      statistic_ids: CONFIG.statistic_ids,
      period: 'hour',
      types: ['mean', 'min', 'max'],
    });
    const f = 10 ** CONFIG.statistics_round_decimals;
    const num = (v) => (v === null || v === undefined ? '' : String(Math.round(v * f) / f));
    for (const id of CONFIG.statistic_ids) {
      for (const r of res[id] || []) {
        const t = Math.floor((typeof r.start === 'number' ? r.start : Date.parse(r.start)) / 1000);
        lines.push(`STAT:${id}|${t}|${num(r.mean)},${num(r.min)},${num(r.max)}`);
      }
    }
  }

  // 4) gzip and save
  const blob = new Blob([lines.join('\n') + '\n'], { type: 'text/plain' });
  const gz = await new Response(blob.stream().pipeThrough(new CompressionStream('gzip'))).blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(gz);
  a.download = CONFIG.file_name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  console.log(`export_history: ${lines.length} lines, ${startIso} .. ${endIso}, saved as ${CONFIG.file_name}`);
})();
