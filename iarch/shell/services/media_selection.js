// Copyright (C) 2026 Safari — GPL-3.0-or-later
function choose(list, preferred) {
    // `Array.from(undefined)` throws, and the player list is exactly that until the
    // toolkit's Mpris service reports for the first time. A surface bound to this
    // asking early would throw out of the whole dock, so "no players yet" answers
    // null the same way an empty list does.
    if (!list || typeof list[Symbol.iterator] !== "function") return null
    let ordered = Array.from(list).filter(function(p) { return p !== null })
    ordered.sort(function(a, b) { return a.dbusName < b.dbusName ? -1 : a.dbusName > b.dbusName ? 1 : 0 })
    let selected = preferred ? ordered.find(function(p) { return p.dbusName === preferred }) : null
    return selected || ordered.find(function(p) { return p.isPlaying }) || ordered[0] || null
}
if (typeof module !== "undefined" && module.exports) module.exports = {choose: choose}
