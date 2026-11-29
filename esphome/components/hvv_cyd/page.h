// Copyright (c) 2026 Ben1991
// Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
// Private/DIY use is free. Commercial sale of this software or pre-flashed
// hardware devices by third parties is strictly prohibited.
// All commercial rights reserved by the original author (Ben1991).
// See LICENSE and README.md for full details.

#pragma once

namespace esphome::hvv_cyd {

inline constexpr char PAGE[] = R"HVVPAGE(<!doctype html>
<html lang="de">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Haltestellen · HVV-Anzeiger</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:flex;flex-direction:column;background:#f3f5f7;color:#172634;font:16px/1.5 system-ui,sans-serif}
header{background:#162d41;color:white}header div,main{max-width:48rem;margin:auto;padding:1rem}main{flex:1}
header span{font-weight:650}h1{font-size:clamp(1.75rem,5vw,2.5rem);line-height:1.2;margin:.35rem 0 .5rem}
h2{font-size:1.2rem;margin:0}h3{font-size:1rem;margin:0}
p{margin:.25rem 0 .7rem}small{display:block;color:#435464;margin:.2rem 0 .5rem}
fieldset{min-width:0;margin:0;padding:0;border:0}section,article{border:1px solid #c9d2db;border-radius:.65rem;padding:1rem;margin:0 0 1rem;background:white}
article{background:#f6f8fa;margin:.65rem 0}label{display:block;font-weight:650;margin-top:.65rem}
input,select,button{font:inherit;min-height:44px;border:1px solid #788897;border-radius:.4rem;padding:.45rem .65rem}
input,select{width:100%;background:white;color:inherit}button{background:white;color:#172634;cursor:pointer;font-weight:600}
button:disabled{opacity:.55;cursor:default}button.primary{background:#b41e32;border-color:#b41e32;color:white}
button.danger{color:#961528}button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #246fba;outline-offset:2px}
[aria-invalid=true]{border-color:#b41e32}.error{color:#961528;font-weight:600}
.warning{border:2px solid #a46b00;border-radius:.65rem;padding:1rem;margin:0 0 1rem;background:#fff4ce;color:#4c3500}
.warning h2{margin:0 0 .4rem}
.row,.actions{display:flex;gap:.6rem;align-items:center;flex-wrap:wrap}.row{justify-content:space-between}
.results{padding:0;list-style:none;margin:.25rem 0}.results button{width:100%;text-align:left;margin:.2rem 0}
.app-footer{max-width:48rem;width:100%;margin:auto;padding:.6rem 1rem 1rem;color:#596b79;text-align:center;font-size:.8rem}.app-footer a{color:#125d91}
[hidden]{display:none!important}
</style>
<header><div><span>HVV-Anzeiger</span><h1>Haltestellen und Routen</h1></div></header>
<main>
  <p id="boot" role="status">Konfiguration wird geladen …</p>
  <form id="editor" hidden>
    <section id="password-warning" class="warning" role="alert" hidden>
      <h2>Standardpasswort aktiv</h2>
      <p>Diese Seite verwendet noch das gemeinsame Standardpasswort <code>hvv-anzeiger</code>. Ändere es, damit andere Geräte im WLAN es nicht erraten können.</p>
      <ol>
        <li>Setze in deiner privaten <code>esphome/secrets.yaml</code> unter <code>cyd_web_password</code> ein eigenes Passwort aus 12 bis 64 druckbaren ASCII-Zeichen; mindestens 16 zufällige Zeichen sind empfehlenswert.</li>
        <li>Verweise in <code>esphome/hvv-cyd.local.yaml</code> unter <code>substitutions</code> mit <code>hvv_cyd_web_password: !secret cyd_web_password</code> darauf.</li>
        <li>Baue die Firmware neu und übertrage sie per OTA oder USB. Die vollständige Anleitung steht in der <a href="https://github.com/Ben1991/hvv-anzeiger/blob/main/docs/esp32-stations.md#im-browser-konfigurieren">CYD-Anleitung</a>.</li>
      </ol>
    </section>
    <fieldset id="fields">
      <div id="stations"></div>
      <button type="button" id="add">Haltestelle hinzufügen</button>
    </fieldset>
    <p id="save-status" role="status"></p>
    <button class="primary" id="save" type="submit">Speichern</button>
  </form>
</main>
<script>
'use strict';
const byId = id => document.getElementById(id);
const form = byId('editor'), fields = byId('fields'), save = byId('save');
const stationList = byId('stations'), saveStatus = byId('save-status');
let stations = [], revision, saving = false, nextId = 0, lookupQueue = Promise.resolve();
let nextLookup = 0;
const blankRoute = () => ({line:'', line_id:'', kind:'direction', value:'', stop_ids:[]});
const blankStation = () => ({name:'', city:'', id:'', label:'', routes:[blankRoute()], options:[]});
const node = (tag, text) => {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  return element;
};
function button(text, action, style) {
  const element = node('button', text);
  element.type = 'button';
  if (style) element.className = style;
  element.addEventListener('click', action);
  return element;
}
function field(parent, label, help, control) {
  control.id = 'field-' + (++nextId);
  const title = node('label', label), hint = node('small', help), error = node('small');
  title.htmlFor = control.id;
  hint.id = control.id + '-help';
  error.id = control.id + '-error';
  error.className = 'error';
  error.setAttribute('aria-live', 'polite');
  control.setAttribute('aria-describedby', hint.id + ' ' + error.id);
  parent.append(title, control, hint, error);
  return {control, error};
}
function setError(field, message) {
  if (!field) return;
  field.error.textContent = message;
  if (message) field.control.setAttribute('aria-invalid', 'true');
  else field.control.removeAttribute('aria-invalid');
}
function select(options, value, change) {
  const control = node('select');
  for (const [key, title] of options) {
    const option = node('option', title);
    option.value = key;
    control.append(option);
  }
  control.value = value;
  control.addEventListener('change', () => change(control.value));
  return control;
}
async function api(path, input) {
  const response = await fetch(path, {
    method: input === undefined ? 'GET' : 'POST',
    headers: {'X-HVV-Config':'1', 'Content-Type':'application/json'},
    body: input === undefined ? undefined : JSON.stringify(input),
    cache:'no-store'
  });
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || 'Die Anfrage konnte nicht abgeschlossen werden.');
    error.field = data.field;
    error.retry = Number(response.headers.get('Retry-After')) || 0;
    throw error;
  }
  return data;
}
function lookup(path, input, current, status, results, show, fallback, empty) {
  status.textContent = 'Wird geladen …';
  results.replaceChildren();
  const run = async () => {
    const delay = nextLookup - performance.now();
    if (delay > 0) await new Promise(resolve => setTimeout(resolve, delay));
    if (!current()) return;
    try {
      const choices = await api(path, input);
      if (!current()) return;
      status.textContent = choices.length ? '' : empty;
      show(choices);
    } catch (error) {
      if (!current()) return;
      status.textContent = error instanceof TypeError || error instanceof SyntaxError
        ? 'Das Gerät antwortet gerade nicht. Prüfe das WLAN und versuche es erneut.'
        : error.message;
      const retry = button('Wiederholen', () =>
        lookup(path, input, current, status, results, show, fallback, empty));
      retry.disabled = error.retry > 0;
      if (retry.disabled) {
        status.textContent += ' Wartezeit: ' + error.retry + ' s.';
        setTimeout(() => { if (current()) retry.disabled = false; }, error.retry * 1000);
      }
      results.append(retry);
      if (fallback) fallback();
    } finally {
      nextLookup = performance.now() + 1150;
    }
  };
  lookupQueue = lookupQueue.then(run, run);
}
function stopSearch(parent, title, example, setStation, getSelected) {
  const input = node('input');
  input.type = 'search';
  input.maxLength = 120;
  input.autocomplete = 'off';
  const searchField = field(parent, title, example, input);
  const status = node('p'), results = node('ul');
  status.setAttribute('role', 'status');
  results.className = 'results';
  let timer, generation = 0;
  function run() {
    clearTimeout(timer);
    const request = ++generation, query = input.value.trim();
    results.replaceChildren();
    status.textContent = '';
    if (query.length < 2) return;
    lookup('/search', {query}, () => parent.isConnected && request === generation,
      status, results, choices => {
        for (const choice of choices) {
          const item = node('li');
          const label = [choice.name, choice.city].filter(Boolean).join(' · ');
          item.append(button(label, () => {
            ++generation;
            setStation(choice);
          }));
          results.append(item);
        }
      }, null, 'Keine Haltestelle gefunden.');
  }
  input.value = getSelected() || '';
  input.addEventListener('input', () => {
    ++generation;
    clearTimeout(timer);
    results.replaceChildren();
    status.textContent = '';
    timer = setTimeout(run, 450);
  });
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      run();
    }
  });
  parent.append(status, results);
  return searchField;
}
function touch() {
  saveStatus.textContent = '';
  validate();
}
function focusField(key) {
  const entry = errors.get(key);
  if (entry) entry.control.focus();
}
const errors = new Map();
function routeEditor(parent, station, route, stationIndex, routeIndex) {
  const path = stationIndex + '.' + routeIndex;
  const box = node('article'), heading = node('div');
  heading.className = 'row';
  heading.append(node('h3', 'Route ' + (routeIndex + 1)), button('Route entfernen', () => {
    station.routes.splice(routeIndex, 1);
    render(stationIndex + '.routes');
  }, 'danger'));
  box.append(heading);
  const allLines = new Map();
  if (route.line_id) allLines.set(route.line_id, route.line);
  for (const option of station.options) allLines.set(option.line_id, option.line);
  const choices = [['', 'Linie wählen'], ...allLines];
  if (route.line && !route.line_id)
    choices[0][1] = route.line + ' · neu auswählen';
  errors.set(path + '.line', field(box, 'Linie', 'Wähle aus, welche Linie angezeigt wird, z. B. 21.',
    select(choices, route.line_id, id => {
      route.line_id = id;
      route.line = allLines.get(id) || '';
      route.value = '';
      route.stop_ids = [];
      render(path + '.line');
    })));
  field(box, 'Filter', 'Wähle Richtung für einen Linienast oder Zielstation für Fahrten über einen bestimmten Halt.',
    select([['direction','Richtung'], ['target','Zielstation']], route.kind, kind => {
      route.kind = kind;
      route.value = '';
      route.stop_ids = [];
      render(path + '.filter');
    }));
  if (route.kind === 'target') {
    const target = node('div');
    box.append(target);
    errors.set(path + '.filter', stopSearch(target, 'Zielstation suchen',
      'Wähle den Halt, den die Fahrt erreichen soll, z. B. Altona.',
      choice => {
        route.value = choice.name;
        route.stop_ids = [choice.id];
        render(path + '.filter');
      }, () => route.value));
    if (route.value) target.append(node('p', 'Gewähltes Ziel · ' + route.value));
  } else {
    const directions = station.options.filter(item => item.line_id === route.line_id && item.stop_ids);
    if (route.value && route.stop_ids.length && !directions.some(item =>
      item.value === route.value && JSON.stringify(item.stop_ids) === JSON.stringify(route.stop_ids))) {
      directions.unshift(route);
    }
    const selected = directions.findIndex(item =>
      item.value === route.value && JSON.stringify(item.stop_ids) === JSON.stringify(route.stop_ids));
    errors.set(path + '.filter', field(box, 'Richtung',
      'Wähle den Linienast, der angezeigt wird, z. B. Richtung Niendorf Nord.',
      select([['', 'Richtung wählen'], ...directions.map((item, i) => [String(i), item.value])],
        selected < 0 ? '' : String(selected), value => {
          const direction = value === '' ? null : directions[Number(value)];
          route.value = direction ? direction.value : '';
          route.stop_ids = direction ? direction.stop_ids : [];
          touch();
        })));
  }
  parent.append(box);
}
function render(focus) {
  const focusId = document.activeElement && document.activeElement.dataset.focus;
  stationList.replaceChildren();
  errors.clear();
  stations.forEach((station, index) => {
    const box = node('section'), heading = node('div');
    heading.className = 'row';
    heading.append(node('h2', station.name || 'Neue Haltestelle'),
      button('Haltestelle entfernen', () => {
        stations.splice(index, 1);
        render();
        byId('add').focus();
      }, 'danger'));
    box.append(heading);
    if (station.city) box.append(node('p', station.city));
    const searchBox = node('div');
    box.append(searchBox);
    errors.set(index + '.station', stopSearch(searchBox,
      station.id ? 'Haltestelle ändern' : 'Haltestelle suchen',
      'Suche den Namen und wähle den Eintrag mit dem passenden Ort, z. B. Altona · Hamburg.',
      choice => {
        const changed = station.id !== choice.id;
        Object.assign(station, choice);
        if (changed) {
          station.routes = [blankRoute()];
          station.options = [];
        }
        render(index + '.station');
      }, () => ''));
    const label = node('input');
    label.autocomplete = 'off';
    label.value = station.label;
    label.addEventListener('input', () => { station.label = label.value; touch(); });
    errors.set(index + '.label', field(box, 'Anzeige-Kürzel (optional)',
      'Kennzeichnet diese Haltestelle neben der Abfahrt, z. B. AL. Leer lassen, um es wegzulassen.', label));
    const lineActions = node('div'), lineStatus = node('p'), lineResults = node('div');
    const routes = node('div');
    function renderRoutes() {
      routes.replaceChildren();
      station.routes.forEach((route, i) => routeEditor(routes, station, route, index, i));
    }
    lineActions.className = 'actions';
    lineStatus.setAttribute('role', 'status');
    const load = button('Verfügbare Linien laden', () => {
      load.disabled = true;
      lookup('/lines', {station: {id:station.id, name:station.name, city:station.city}},
        () => box.isConnected, lineStatus, lineResults, choices => {
          load.disabled = false;
          if (choices.length) {
            station.options = choices;
            renderRoutes();
            if (!saving) validate();
            lineStatus.textContent = 'Linienauswahl ist verfügbar.';
          }
        }, () => { load.disabled = false; }, 'Keine Linien gefunden.');
    });
    load.disabled = !station.id;
    load.dataset.focus = 'lines-' + index;
    lineActions.append(load);
    if (station.options.length) lineStatus.textContent = 'Linienauswahl ist verfügbar.';
    renderRoutes();
    box.append(lineActions, lineStatus, lineResults, routes);
    const add = button('Route hinzufügen', () => {
      station.routes.push(blankRoute());
      render(index + '.' + (station.routes.length - 1) + '.line');
    });
    add.disabled = !station.id || station.routes.length >= 8;
    box.append(add);
    errors.set(index + '.routes', {control: load, error: node('small')});
    const routesError = errors.get(index + '.routes').error;
    routesError.className = 'error';
    routesError.setAttribute('role', 'status');
    box.append(routesError);
    stationList.append(box);
  });
  byId('add').disabled = stations.length >= 4;
  touch();
  if (focus) focusField(focus);
  else if (focusId) stationList.querySelector('[data-focus="' + focusId + '"]')?.focus();
}
function validate() {
  const problems = new Map();
  if (!stations.length) problems.set('stations', 'Füge mindestens eine Haltestelle hinzu.');
  const seen = new Set();
  stations.forEach((station, i) => {
    if (!station.id) problems.set(i + '.station', 'Wähle eine Haltestelle aus den Suchtreffern.');
    else if (seen.has(station.id)) problems.set(i + '.station', 'Diese Haltestelle ist bereits eingetragen.');
    seen.add(station.id);
    if (!/^[A-Za-z0-9ÄÖÜäöüß]{0,3}$/.test(station.label))
      problems.set(i + '.label', 'Verwende bis zu drei Buchstaben oder Ziffern.');
    if (!station.routes.length) problems.set(i + '.routes', 'Füge mindestens eine Route hinzu.');
    const lines = new Set(), names = new Set();
    station.routes.forEach((route, j) => {
      const path = i + '.' + j;
      if (!route.line_id) problems.set(path + '.line', 'Lade die Linien und wähle eine aus.');
      else if (lines.has(route.line_id) || names.has(route.line))
        problems.set(path + '.line', 'Diese Linie ist für die Haltestelle bereits gewählt.');
      lines.add(route.line_id);
      names.add(route.line);
      if (!route.value || !route.stop_ids.length)
        problems.set(path + '.filter', 'Wähle ' + (route.kind === 'target' ? 'eine Zielstation.' : 'eine Richtung.'));
      else if (route.stop_ids.includes(station.id))
        problems.set(path + '.filter', 'Wähle einen Halt nach der Einstiegshaltestelle.');
    });
  });
  for (const [key, field] of errors) setError(field, problems.get(key));
  if (!problems.size && new TextEncoder().encode(JSON.stringify(records())).length > 6144)
    problems.set('stations', 'Die Konfiguration ist zu groß. Entferne eine Route oder Haltestelle.');
  if (problems.has('stations')) saveStatus.textContent = problems.get('stations');
  save.disabled = saving || problems.size !== 0;
  return !problems.size;
}
function records() {
  return stations.map(({options, ...station}) => station);
}
byId('add').addEventListener('click', () => {
  stations.push(blankStation());
  render((stations.length - 1) + '.station');
});
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (saving || !validate()) return;
  saving = fields.disabled = save.disabled = true;
  saveStatus.textContent = 'Wird gespeichert …';
  try {
    const response = await api('/config', {revision, stations:records()});
    revision = response.revision;
    saveStatus.textContent = 'Gespeichert.';
  } catch (error) {
    saveStatus.textContent = error instanceof TypeError || error instanceof SyntaxError
      ? 'Speichern konnte nicht bestätigt werden. Prüfe das WLAN und versuche es erneut.'
      : error.message;
    setError(errors.get(error.field), error.message);
  } finally {
    saving = fields.disabled = save.disabled = false;
  }
});
async function init() {
  const boot = byId('boot');
  boot.textContent = 'Konfiguration wird geladen …';
  try {
    const state = await api('/config');
    revision = state.revision;
    byId('password-warning').hidden = state.password_is_default !== true;
    stations = state.stations.map(station => ({
      ...blankStation(), ...station,
      routes: (station.routes || []).map(route => ({...blankRoute(), ...route}))
    }));
    boot.hidden = true;
    form.hidden = false;
    render();
  } catch {
    boot.textContent = 'Die Konfiguration konnte nicht geladen werden. ';
    boot.append(button('Wiederholen', init));
  }
}
async function loadAppInfo() {
  try {
    const response = await fetch('/api/info', {
      headers: {'X-HVV-Config':'1'}, cache:'no-store'
    });
    if (!response.ok) return;
    const data = await response.json();
    const version = data.meta && data.meta.version;
    if (typeof version === 'string')
      byId('app-version').textContent = version;
  } catch {}
}
init();
loadAppInfo();
</script>
</main>
<footer class="app-footer">HVV-Anzeiger <span id="app-version">wird geladen …</span> by Ben1991 &ndash; Free for personal use only | <a href="https://github.com/Ben1991/hvv-anzeiger" target="_blank" rel="noopener noreferrer">GitHub</a></footer>
</html>)HVVPAGE";

}  // namespace esphome::hvv_cyd
