/* The three lens marks open one part of the record at a time. Without this file every part is shown and the marks are plain links. */
(function () {
  "use strict";
  var links = [].slice.call(document.querySelectorAll(".key a"));
  var show = function (id) {
    links.forEach(function (a) {
      var mine = a.hash === "#" + id;
      document.querySelector(a.hash).hidden = !mine;
      if (mine) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
    });
  };
  var fromUrl = function () {
    var hit = links.filter(function (a) { return a.hash === location.hash; })[0];
    if (hit || !location.hash) show((hit || links[0]).hash.slice(1));
  };
  links.forEach(function (a) {
    a.addEventListener("click", function (e) { e.preventDefault(); history.replaceState(null, "", a.hash); show(a.hash.slice(1));
      document.getElementById("record").scrollIntoView(); });
  });
  show(links[0].hash.slice(1)); fromUrl();
  window.addEventListener("hashchange", fromUrl);
})();
