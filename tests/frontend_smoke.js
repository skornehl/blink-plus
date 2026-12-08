// Runs the dashboard files against a minimal fake page (no browser needed) and checks that the
// card, the sidebar page and the talk button draw without errors and show their text in the
// language of the Home Assistant user profile.   Run:  node tests/frontend_smoke.js
"use strict";
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const FRONTEND = path.join(__dirname, "..", "custom_components", "blink_plus", "frontend");

class FakeElement {
  constructor(tag = "div") {
    this.tagName = tag;
    this.children = [];
    this.dataset = {};
    this._attrs = {};
    this._listeners = {};
    this._found = new Map();
    this.hidden = false;
    this.textContent = "";
    this.style = {setProperty() {}};
    this.classList = {toggle() {}, add() {}, remove() {}};
    this.port = {};
  }
  attachShadow() { this.shadowRoot = new FakeElement("shadow"); return this.shadowRoot; }
  querySelector(selector) {
    if (!this._found.has(selector)) this._found.set(selector, new FakeElement(selector));
    return this._found.get(selector);
  }
  setAttribute(name, value) { this._attrs[name] = String(value); }
  getAttribute(name) { return name in this._attrs ? this._attrs[name] : null; }
  removeAttribute(name) { delete this._attrs[name]; }
  addEventListener(type, handler) { (this._listeners[type] = this._listeners[type] || []).push(handler); }
  removeEventListener() {}
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  remove() {}
  pause() {}
  load() {}
  play() { return Promise.resolve(); }
  canPlayType() { return ""; }
  setPointerCapture() {}
  get isConnected() { return true; }
  // All text below this element, for the assertions.
  get allText() {
    const own = typeof this.textContent === "string" ? this.textContent : "";
    const nested = [...this.children, ...this._found.values(), this.shadowRoot]
      .filter((node) => node instanceof FakeElement || typeof node === "string")
      .map((node) => (typeof node === "string" ? node : node.allText + " " + (node.title || "")));
    return [own, ...nested].join(" ");
  }
}

function page() {
  const registry = new Map();
  const windowListeners = {};
  const window = {
    isSecureContext: true,
    location: {search: ""},
    customCards: [],
    AudioContext: class {},
    AudioWorkletNode: class {},
    addEventListener(type, handler) { (windowListeners[type] = windowListeners[type] || []).push(handler); },
    removeEventListener() {},
    dispatchEvent(event) { for (const handler of windowListeners[event.type] || []) handler(event); return true; },
  };
  const document = {
    hidden: false,
    head: new FakeElement("head"),
    addEventListener() {},
    removeEventListener() {},
    createElement(tag) { return registry.has(tag) ? new (registry.get(tag))() : new FakeElement(tag); },
  };
  const context = vm.createContext({
    window, document, console, setTimeout, clearTimeout, setInterval, clearInterval, URLSearchParams,
    HTMLElement: FakeElement,
    Event: class { constructor(type) { this.type = type; } },
    navigator: {mediaDevices: {getUserMedia() {}}},
    customElements: {define(name, cls) { registry.set(name, cls); }, get(name) { return registry.get(name); }},
    fakeImport() { return Promise.resolve(); },
  });
  const run = (file) => {
    // The files load each other with import("./x.js"); here each one is run by hand instead.
    const source = fs.readFileSync(path.join(FRONTEND, file), "utf8").replace(/\bimport\(/g, "fakeImport(");
    vm.runInContext(source, context, {filename: file});
  };
  return {window, document, registry, run};
}

// With renamed, the entity ids no longer end in the English names (a translated or renamed id);
// the card then has to find its entities by their translation key.
function hass(language, renamed = false) {
  const camera = "camera.front_door";
  const device = {device_id: "d1", platform: "blink_plus"};
  const base = hassEntities(language, camera, device);
  if (!renamed) return base;
  const newId = (id) => id.replace(/_take_snapshot$/, "_bild").replace(/_record_local_clip$/, "_clip")
    .replace(/_motion_detection$/, "_bewegungserkennung").replace(/_spotlight$/, "_strahler")
    .replace(/_pan_tilt_(\w+)$/, "_schwenken_$1").replace(/_armed$/, "_scharf");
  const keys = {_take_snapshot: "snapshot", _record_local_clip: "record", _motion_detection: "motion_enabled",
    _spotlight: "spotlight", _armed: "armed"};
  const keyOf = (id) => {
    const tilt = id.match(/_pan_tilt_(\w+)$/);
    if (tilt) return "pan_tilt_" + tilt[1];
    const ending = Object.keys(keys).find((suffix) => id.endsWith(suffix));
    return ending ? keys[ending] : undefined;
  };
  const entities = {};
  const states = {};
  for (const [id, entry] of Object.entries(base.entities)) {
    entities[newId(id)] = {...entry, translation_key: keyOf(id)};
  }
  for (const [id, entry] of Object.entries(base.states)) states[newId(id)] = {...entry, entity_id: newId(id)};
  return {...base, entities, states};
}

function hassEntities(language, camera, device) {
  const state = (entity_id, value, attributes = {}) => ({entity_id, state: value, attributes});
  return {
    locale: {language},
    language,
    entities: {
      [camera]: device,
      "button.front_door_take_snapshot": device,
      "button.front_door_record_local_clip": device,
      "switch.front_door_motion_detection": device,
      "light.front_door_spotlight": device,
      "sensor.front_door_temperature": device,
      "binary_sensor.front_door_battery": device,
      "switch.home_armed": {device_id: "n1", platform: "blink_plus"},
      ...Object.fromEntries(["up", "left", "home", "right", "down"].map(
        (action) => ["button.front_door_pan_tilt_" + action, device])),
    },
    states: {
      [camera]: state(camera, "idle", {friendly_name: "Front door"}),
      "button.front_door_take_snapshot": state("button.front_door_take_snapshot", "unknown"),
      "button.front_door_record_local_clip": state("button.front_door_record_local_clip", "unknown"),
      "switch.front_door_motion_detection": state("switch.front_door_motion_detection", "on"),
      "light.front_door_spotlight": state("light.front_door_spotlight", "off"),
      "sensor.front_door_temperature": state("sensor.front_door_temperature", "70",
        {friendly_name: "Front door Temperature", unit_of_measurement: "°F"}),
      "binary_sensor.front_door_battery": state("binary_sensor.front_door_battery", "off",
        {friendly_name: "Front door Battery"}),
      "switch.home_armed": state("switch.home_armed", "on", {friendly_name: "Home Armed"}),
      ...Object.fromEntries(["up", "left", "home", "right", "down"].map(
        (action) => ["button.front_door_pan_tilt_" + action, state("button.front_door_pan_tilt_" + action, "unknown")])),
    },
    callService() { return Promise.resolve(); },
    callWS() { return new Promise(() => {}); },
  };
}

// What the three elements show for a language, with the translations loaded first or last.
function shown(language, translationsFirst, renamed = false) {
  const {window, registry, run} = page();
  if (translationsFirst) run("blink-plus-i18n.js");
  run("blink-plus-ptt.js");
  run("blink-plus-camera-card.js");
  run("blink-plus-panel.js");

  const card = new (registry.get("blink-plus-camera-card"))();
  card.setConfig({entity: "camera.front_door", autoplay: false});
  card.connectedCallback();
  card.hass = hass(language, renamed);
  // Draw the parts that only appear while video is playing (talk button, pan/tilt pad).
  card.live = true;
  card.played = true;
  card.render();

  const panel = new (registry.get("blink-plus-panel"))();
  panel.connectedCallback();
  panel.hass = hass(language, renamed);

  const talk = new (registry.get("blink-plus-ptt"))();
  talk.setConfig({entity: "camera.front_door"});
  talk.connectedCallback();
  talk.hass = hass(language);
  talk.paint("Talking...");

  if (!translationsFirst) run("blink-plus-i18n.js"); // the late arrival redraws what is on the page
  assert.ok(window.blinkPlusTranslations.fr, "translations loaded");
  return {card: card.allText, panel: panel.allText, talk: talk.allText};
}

const english = shown("en", true);
assert.match(english.card, /Start live view|Stop live view/);
assert.match(english.card, /New picture/);
assert.match(english.card, /Motion detection: on/);
assert.match(english.card, /Spotlight: off/);
assert.match(english.card, /Tilt up/);
assert.match(english.card, /Temperature: /);
assert.match(english.panel, /Home: armed/);
assert.match(english.talk, /Hold to talk/);
assert.match(english.talk, /Talking\.\.\./);

for (const first of [true, false]) {
  const french = shown("fr-CA", first); // a regional language falls back to its base language
  const when = first ? "translations loaded first" : "translations loaded last";
  assert.match(french.card, /Nouvelle photo/, when);
  assert.match(french.card, /Détection de mouvement : activée/, when);
  assert.match(french.card, /Spot : éteint/, when);
  assert.match(french.card, /Incliner vers le haut/, when);
  assert.match(french.card, /Température: /, when);
  assert.match(french.card, /Batterie: /, when);
  assert.doesNotMatch(french.card, /New picture|Motion detection|Tilt up/, when);
  assert.match(french.panel, /Home : armé/, when);
  assert.match(french.talk, /Maintenir pour parler/, when);
  assert.match(french.talk, /Parole en cours\.\.\./, when);
}

const german = shown("de", true);
assert.match(german.card, /Neues Bild/);
assert.match(german.panel, /Home: scharf/);
assert.match(german.talk, /Zum Sprechen halten/);

// Entity ids that do not end in the English names (translated or renamed): the card and the
// sidebar page find the buttons, switches and light by their translation key.
const renamed = shown("de", true, true);
assert.match(renamed.card, /Bewegungserkennung: an/);
assert.match(renamed.card, /Strahler: aus/);
assert.match(renamed.card, /Nach oben neigen/);
assert.match(renamed.panel, /Home: scharf/);

// A language without translations stays English.
assert.match(shown("nl", true).card, /New picture/);

// Entities Home Assistant only restored from its registry (a camera and a system removed from the
// Blink account): no card, no arm button, and the card picker does not suggest the camera.
{
  const {registry, run} = page();
  run("blink-plus-camera-card.js");
  run("blink-plus-panel.js");
  const base = hass("en");
  const gone = (entity_id, friendly_name) =>
    ({entity_id, state: "unavailable", attributes: {restored: true, friendly_name}});
  const withGone = {
    ...base,
    entities: {
      ...base.entities,
      "camera.old_porch": {device_id: "d2", platform: "blink_plus"},
      "switch.cabin_armed": {device_id: "n2", platform: "blink_plus"},
    },
    states: {
      "camera.old_porch": gone("camera.old_porch", "Old porch"),
      "switch.cabin_armed": gone("switch.cabin_armed", "Cabin Armed"),
      ...base.states,
    },
  };
  const panel = new (registry.get("blink-plus-panel"))();
  panel.connectedCallback();
  panel.hass = withGone;
  assert.deepStrictEqual([...panel.cards.keys()], ["camera.front_door"]);
  assert.deepStrictEqual([...panel.armButtons.keys()], ["switch.home_armed"]);
  assert.strictEqual(registry.get("blink-plus-camera-card").getStubConfig(withGone).entity, "camera.front_door");
}
console.log("frontend smoke test OK");
