/* Con bot ở nút chat diễn lần lượt: tung hứng, trét keo dán gạch, chà ron, lăn chống thấm.
   Hình nằm trong templates/components/chatbot.html. Tay chân tính theo vị trí dụng cụ
   nên tay luôn cầm đúng chỗ; chỉ chạy lúc đang diễn. */
(function () {
  "use strict";

  var bot = document.getElementById("chatbotButton");
  var work = bot && bot.querySelector(".bot-work");
  if (!work || matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var ACTS = ["act-juggle", "act-tile", "act-grout", "act-water"];
  var FLOOR = 800;
  var TOP = 90;
  var COLS = [522, 768];

  function part(name) { return work.querySelector('[data-p="' + name + '"]'); }
  function parts(name) { return [].slice.call(work.querySelectorAll('[data-p="' + name + '"]')); }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function mix(a, b, k) { return a + (b - a) * k; }
  // 0 -> 1 mượt trong khoảng giây a đến b
  function ease(t, a, b) { var k = clamp((t - a) / (b - a), 0, 1); return k * k * (3 - 2 * k); }
  function move(el, x, y, more) { el.setAttribute("transform", "translate(" + x.toFixed(1) + " " + y.toFixed(1) + ")" + (more || "")); }
  function grow(el, x, y, sx, sy) { move(el, x, y, " scale(" + sx.toFixed(3) + " " + sy.toFixed(3) + ") translate(" + -x + " " + -y + ")"); }

  function line(el) { el.setAttribute("d", "M" + [].slice.call(arguments, 1).map(Math.round).join(" ")); }

  // Tay hoặc chân hai đốt, gập ở khuỷu hoặc gối
  function limb(el, x1, y1, x2, y2, len, side) {
    var dx = x2 - x1, dy = y2 - y1;
    var d = Math.sqrt(dx * dx + dy * dy) || 1;
    var h = Math.sqrt(Math.max(0, len * len - d * d / 4)) * side;
    var ex = (x1 + x2) / 2 - dy / d * h, ey = (y1 + y2) / 2 + dx / d * h;
    if (el) line(el, x1, y1, ex, ey, x2, y2);
    return { x: ex, y: ey };
  }

  // Tay co ngắn lại khi với gần, khuỷu luôn trĩu xuống dưới
  function arm(el, x1, y1, x2, y2) {
    var d = Math.sqrt((x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1));
    var e = limb(null, x1, y1, x2, y2, Math.max(75, Math.min(215, d * 0.6)), clamp((x2 - x1) / 60, -1, 1));
    var p = el.children;
    line(p[0], x1, y1, e.x, e.y, x2, y2);
    line(p[1], x1, y1, e.x, e.y, x2, y2);
    // Tay áo ngắn, dài 52px tính từ vai, bo đen ở cuối
    var ux = e.x - x1, uy = e.y - y1, u = Math.sqrt(ux * ux + uy * uy) || 1;
    ux /= u; uy /= u;
    line(p[2], x1, y1, x1 + ux * 40, y1 + uy * 40);
    line(p[3], x1, y1, x1 + ux * 40, y1 + uy * 40);
    line(p[4], x1 + ux * 44, y1 + uy * 44, x1 + ux * 60, y1 + uy * 60);
  }

  var body = part("body"), head = part("head");
  var armR = part("arm-r"), armL = part("arm-l"), handR = part("hand-r"), handL = part("hand-l");
  var legs = [part("leg-l"), part("leg-r")], feet = [part("foot-l"), part("foot-r")];

  // stand, hipY: chỗ đứng và độ cao hông (bỏ trống thì tự theo tay phải); r, l: chỗ hai tay cần tới; cheer 0..1: giơ tay ăn mừng khi xong việc
  function pose(t, r, l, cheer, stand, hipY) {
    var x = stand || clamp(r.x - 200, 262, 470);
    var hip = hipY || clamp(mix(625, 725, (r.y - 130) / 600), 625, 725);
    hip = mix(hip, 645 - Math.abs(Math.sin(t * 7)) * 22, cheer);
    var neck = hip - 105;

    legs.forEach(function (leg, i) {
      var side = i ? 1 : -1;
      var u = x / 80 + i * 0.5, n = Math.floor(u);
      var k = clamp((u - n - 0.5) * 2, 0, 1);
      var fx = (n + k - i * 0.5 + 0.25) * 80 + side * 34;
      var fy = FLOOR - 14 - Math.sin(k * Math.PI) * 30;
      limb(leg, x + side * 24, hip - 6, fx, fy, 88, -1);
      move(feet[i], fx, fy);
    });
    move(body, x, neck);
    move(head, x, neck - 62, " rotate(" + mix(clamp((r.y - 430) / 30, -10, 10), Math.sin(t * 7) * 7, cheer).toFixed(1) + ") scale(.42) translate(-488 -480)");

    var wave = Math.sin(t * 14) * 26;
    var rx = mix(r.x, x + 135 + wave, cheer), ry = mix(r.y, neck - 120, cheer);
    var lx = mix(l.x, x - 125 - wave, cheer), ly = mix(l.y, neck - 90, cheer);
    arm(armR, x + 46, neck + 24, rx, ry);
    arm(armL, x - 46, neck + 24, lx, ly);
    move(handR, rx, ry);
    move(handL, lx, ly);
  }

  // Chỗ nắm trên cán dụng cụ đang nghiêng "deg" độ, cách đầu dụng cụ "len"
  function grip(x, y, deg, len) {
    var a = deg * Math.PI / 180;
    return { x: x - Math.sin(a) * len, y: y + Math.cos(a) * len };
  }

  // Tung hứng kiểu xiếc: hai tay ném chéo qua lại cho nhau, mỗi món đi hết một vòng trong 2,4 giây
  var items = parts("item");
  function juggleAct(t) {
    var X = 488, IN = 115, OUT = 205;
    items.forEach(function (item, i) {
      var u = (t / 2.4 + i / 3) % 1, from = u < 0.5 ? 1 : -1, v = (u % 0.5) * 2, k;
      if (v < 0.7) { // đang bay sang tay kia
        k = v / 0.7;
        move(item, X + from * mix(IN, -OUT, k), 575 - 4 * 375 * k * (1 - k), " rotate(" + (from * (14 - 28 * k)).toFixed(1) + ")");
      } else { // nằm trong tay, đưa vào trong để ném trả
        k = (v - 0.7) / 0.3;
        move(item, X - from * mix(OUT, IN, k), 575 + Math.sin(k * Math.PI) * 34, " rotate(" + (from * -14) + ")");
      }
    });
    function hand(side, w) {
      var k = w < 0.55 ? ease(w, 0, 0.55) : (w - 0.55) / 0.45;
      return w < 0.55
        ? { x: X + side * mix(IN, OUT, k), y: 625 }
        : { x: X + side * mix(OUT, IN, k), y: 625 + Math.sin(k * Math.PI) * 34 };
    }
    pose(t, hand(1, (t / 0.8) % 1), hand(-1, (t / 0.8 + 0.5) % 1), 0, X, 652 + Math.sin(t / 0.4 * Math.PI) * 8);
  }

  var glue = parts("glue"), tiles = parts("tile"), trowel = part("trowel");
  function tileAct(t) {
    var up = ease(t, 0.5, 2.1), over = ease(t, 2.1, 2.6), down = ease(t, 2.6, 4.2);
    var bx = mix(COLS[0], COLS[1], over) + Math.sin(t * 9) * 10;
    var by = mix(mix(770, 120, up), 770, down);
    grow(glue[0], 0, FLOOR, 1, up);
    grow(glue[1], 0, TOP, 1, down);
    move(trowel, bx, by);
    trowel.style.opacity = 1 - ease(t, 4.2, 4.5);

    var r = { x: bx - 20, y: by }, l = { x: r.x - 290, y: 640 + Math.sin(t * 5) * 20 };
    // Ốp xong cột phải mới bước qua cột trái
    var stand = mix(clamp(r.x - 200, 262, 470), 290, ease(t, 6.2, 7.2));
    [[1, 0], [1, 1], [0, 0], [0, 1]].forEach(function (cell, i) {
      var start = 4.4 + i * 1.1;
      var k = ease(t, start + 0.15, start + 0.8);
      var tx = COLS[cell[0]], ty = cell[1] ? 627 : 271;
      var press = Math.sin(clamp((t - start - 0.8) / 0.3, 0, 1) * Math.PI) * 0.05;
      var cx = mix(stand + 80, tx, k), cy = mix(690, ty, k), s = mix(0.35, 1, k) - press;
      tiles[i].style.opacity = ease(t, start, start + 0.15);
      move(tiles[i], cx, cy, " scale(" + s.toFixed(3) + ")");
      var hold = ease(t, start - 0.3, start + 0.1); // tay rời việc trước để ôm viên gạch mới
      r = { x: mix(r.x, cx - 20 * s, hold), y: mix(r.y, cy + 40 * s, hold) };
      l = { x: mix(l.x, cx - 100 * s, hold), y: mix(l.y, cy + 90 * s, hold) };
    });
    pose(t, r, l, ease(t, 8.9, 9.3), stand);
  }

  var down = part("grout-down"), across = part("grout-across"), bottle = part("bottle");
  function groutAct(t) {
    var a = ease(t, 0.5, 3.8), b = ease(t, 3.8, 4.7), c = ease(t, 4.7, 8.3);
    var x = mix(mix(644, 402, b), 892, c), y = mix(mix(TOP, FLOOR - 10, a), 440, b);
    var deg = mix(mix(mix(58, 100, a), 25, b), 72, c);
    grow(down, 0, TOP, 1, a);
    grow(across, 400, 0, c, 1);
    move(bottle, x, y, " rotate(" + deg.toFixed(1) + ")");
    bottle.style.opacity = 1 - ease(t, 8.4, 8.7);
    pose(t, grip(x, y, deg, 190), grip(x, y, deg, 300), ease(t, 8.6, 9));
  }

  var coats = parts("coat"), roller = part("roller"), pole = part("pole"), drops = parts("drop");
  function waterAct(t) {
    var a = ease(t, 0.5, 3.1), over = ease(t, 3.1, 3.7), b = ease(t, 3.7, 6.3);
    var x = mix(COLS[0], COLS[1], over);
    var p = over > 0 ? mix(1 - over, 1, b) : a;
    // Lăn xuống rồi kéo ngược lên một chút, như thợ lăn thật
    var y = clamp(mix(TOP, 750, p) - Math.abs(Math.sin(t * 5)) * 90 * (1 - over * (1 - over) * 4), 110, 750);
    var deg = mix(35, 82, (y - 110) / 640);
    grow(coats[0], 0, TOP - 20, 1, a);
    grow(coats[1], 0, TOP - 20, 1, b);
    move(roller, x, y);
    pole.setAttribute("transform", "rotate(" + deg.toFixed(1) + ")");
    roller.style.opacity = 1 - ease(t, 6.4, 6.7);
    drops.forEach(function (drop, i) {
      var q = (t - 6.7 - i * 0.35) / 1.3;
      var on = q > 0 && q < 2, f = q % 1;
      drop.style.opacity = on ? (f < 0.8 ? 1 : (1 - f) * 5) : 0;
      if (!on) return;
      var dx = 560 + i * 110, hit = 300 + i * 90;
      if (f < 0.45) move(drop, dx, mix(60, hit, f * f / 0.2025));
      else { // chạm lớp chống thấm thì văng ra
        var g = (f - 0.45) / 0.55;
        move(drop, dx + g * 110, hit - Math.sin(g * Math.PI * 0.8) * 130, " scale(" + mix(1, 0.45, g).toFixed(2) + ")");
      }
    });
    pose(t, grip(x, y, deg, 210), grip(x, y, deg, 320), ease(t, 6.6, 7));
  }

  var DRAW = { "act-juggle": juggleAct, "act-tile": tileAct, "act-grout": groutAct, "act-water": waterAct };
  var next = 0, playing = false;
  try {
    next = Number(sessionStorage.getItem("briconAct")) || 0; // qua trang khác thì diễn tiếp màn sau
  } catch (error) {}

  function play() {
    if (document.hidden || playing) return;
    var act = ACTS[next % ACTS.length], draw = DRAW[act];
    var length = act === "act-juggle" ? 7200 : 10000;
    next = (next + 1) % ACTS.length;
    try {
      sessionStorage.setItem("briconAct", next);
    } catch (error) {}
    playing = true;

    var start = performance.now();
    draw(0);
    requestAnimationFrame(function frame(now) {
      if (!playing) return;
      draw(clamp((now - start) / 1000, 0, 10));
      requestAnimationFrame(frame);
    });
    bot.classList.add("acting", act);
    setTimeout(function () { bot.classList.add("act-end"); }, length);
    setTimeout(function () {
      bot.classList.remove("acting", act, "act-end");
      playing = false;
    }, length + 600);
  }

  bot.briconDraw = DRAW; // để xem thử từng khoảnh khắc khi chỉnh sửa
  setTimeout(play, 2000);
  setInterval(play, 20000);
  bot.addEventListener("mouseenter", play);
})();
