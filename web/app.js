const $ = (s) => document.querySelector(s),
  V = (id) => $("#" + id)?.value || "",
  keys = Object.keys,
  entries = Object.entries;
let D,
  N,
  R,
  X = "Trial",
  run = "Base",
  tab = 0,
  group = "",
  rel = "",
  path = [],
  order = [],
  rule = "R13",
  full = false,
  back = null;
const esc = (x) =>
  String(x ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const name = (x) => N[x]?.name || x,
  btn = (label, fn, hot = false) =>
    `<button class="${hot ? "hot" : ""}" onclick="${fn}">${esc(label)}</button>`;
const sel = (id, ls, v = "", fn = "", label = name) =>
  `<select id="${id}" onchange="${fn}">${ls.map((x) => `<option value="${esc(x)}" ${x === v ? "selected" : ""}>${esc(label(x))}</option>`).join("")}</select>`;
const input = (id, ph, v = "") =>
  `<input id="${id}" placeholder="${ph}" value="${esc(v)}">`;
const table = (cols, rows) =>
  "<table><tr>" +
  cols.map((x) => "<th>" + x + "</th>").join("") +
  "</tr>" +
  rows
    .map(
      (row) =>
        "<tr>" + row.map((x) => "<td>" + esc(x) + "</td>").join("") + "</tr>",
    )
    .join("") +
  "</table>";
const det = (t, h) =>
    "<details><summary>" + esc(t) + "</summary>" + h + "</details>",
  sec = (h) => "<section>" + h + "</section>";
async function api(op, args = {}) {
  $("#err").textContent = "";
  let a = await (
    await fetch("/api", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ op, ...args }),
    })
  ).json();
  if (a.error) {
    $("#err").textContent = a.error;
    throw Error(a.error);
  }
  if (a.confirm)
    return confirm(a.confirm) ? api(op, { ...args, confirm: true }) : null;
  return a;
}
async function act(op, args = {}) {
  let a = await api(op, args);
  if (!a) return;
  D = a;
  N = D.nodes;
  R = D.rel;
  order = [];
  path = [];
  back = null;
  if (["node", "class", "instance", "mirror"].includes(op)) {
    X = args.id;
    group = rel = "";
    full = false;
  }
  if (op === "delete") X = N.Trial ? "Trial" : keys(N)[0];
  if (op === "rule") rule = args.id;
  if (!D.logs["f_" + run]) run = keys(D.logs)[0]?.slice(2) || "";
  if (!N[X]) X = keys(N)[0];
  if (D.logs["f_" + X] && tab === 1) run = X;
  draw();
}
function go(t, x = X) {
  if (run !== x) back = null;
  tab = t;
  X = x;
  order = [];
  path = [];
  group = rel = "";
  full = false;
  if (D.logs["f_" + x]) run = x;
  draw();
  scrollTo(0, 0);
}
function panel() {
  let z = D.last;
  if (!z.op)
    return "<h2>Что изменилось</h2>Исходная база загружена.<p>Выберите вершину графа или запустите мониторинг.</p>";
  return (
    '<h2>Что изменилось</h2><span class="tag">' +
    esc(z.op + " · " + z.id) +
    "</span><b>1. Проверка</b>Словарь и SHACL пройдены<b>2. Сеть</b>" +
    esc(z.note || "Граф обновлён") +
    (z.op === "node"
      ? btn("Создать фрейм", "act('mirror',{id:D.last.id})")
      : "") +
    "<b>3. Фреймы и типы</b>" +
    esc((z.types["f_" + z.id] || []).join(" → ") || "Иерархия пересчитана") +
    det(
      "Все типы",
      entries(z.types)
        .map(([k, v]) => esc(k + " → " + v.join(", ")))
        .join("<br>"),
    ) +
    "<b>4. Демоны</b>" +
    esc(z.events.join(" · ") || "Нет вызовов") +
    "<b>5. Вывод</b>" +
    [...z.plus.map((x) => "+ " + x), ...z.minus.map((x) => "− " + x)]
      .map(esc)
      .join("<br>") +
    (z.plus.length + z.minus.length ? "" : "Без изменений") +
    "<b>6. Следующая сцена</b>" +
    esc(z.branch) +
    "<b>7. Сохранено в TriG</b>" +
    ["added", "removed"]
      .map((k, i) =>
        det(
          (i ? "Удалено " : "Добавлено ") + z[k].length,
          z[k].map(esc).join("<br>"),
        ),
      )
      .join("")
  );
}
function graph(fr) {
  let ed = (fr ? D.fe : D.edges).filter(
    ([a, p, b]) =>
      (!group || [a, b].every((x) => N[x].group === group)) &&
      (!rel || p === rel),
  );
  if (!full && !group && !rel && !order.length)
    ed = ed.filter(([a, p, b]) => a === X || b === X);
  let ids = [...new Set(ed.flatMap(([a, p, b]) => [a, b]))];
  if (full && !rel)
    ids = keys(N).filter(
      (x) => (!group || group === N[x].group) && (!fr || D.cards["f_" + x]),
    );
  if (order.length) {
    ids = order;
    ed = ed.filter(([a, p, b]) => ids.includes(a) && ids.includes(b));
  }
  if (!ids.length && !group && !rel) ids = [X];
  if (!ids.length) return "Нет связей по фильтру";
  let colors = [
      "#d5e9ff",
      "#ffe9b9",
      "#d0f0e2",
      "#e0e5ff",
      "#f4e3cd",
      "#f9dbe1",
      "#e6dcfc",
    ],
    groups = [...new Set(keys(N).map((x) => N[x].group))];
  let pos = {},
    h = Math.max(235, Math.ceil(ids.length / 3) * 85),
    local = !full && !group && !rel && !order.length;
  if (local) {
    h = Math.max(220, Math.ceil((ids.length - 1) / 2) * 70);
    pos[X] = [495, h / 2];
    ids
      .filter((x) => x !== X)
      .forEach(
        (x, i) => (pos[x] = [i % 2 ? 855 : 135, 36 + 70 * Math.floor(i / 2)]),
      );
  } else
    ids.forEach(
      (x, i) => (pos[x] = [145 + (i % 3) * 350, 38 + 85 * Math.floor(i / 3)]),
    );
  let svg =
    '<svg viewBox="0 0 990 ' +
    h +
    '"><defs><marker id="arr" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto"><path d="M0 0L6 3L0 6Z" fill="#466580"/></marker></defs>';
  for (let [a, p, b] of ed) {
    let [x, y] = pos[a],
      [u, v] = pos[b],
      k = 1 / Math.max(Math.abs(u - x) / 118, Math.abs(y - v) / 21),
      hit =
        path.includes(a) &&
        path.includes(b) &&
        Math.abs(path.indexOf(a) - path.indexOf(b)) === 1;
    svg += `<line x1="${x}" y1="${y}" x2="${u + (x - u) * k}" y2="${v + (y - v) * k}" stroke="${hit ? "#ed7431" : "#93abbb"}" stroke-width="${hit ? 4 : 1.6}" marker-end="url(#arr)"><title>${esc(name(a) + " → " + p + " → " + name(b))}</title></line>`;
    if (local || ids.length < 9)
      svg += `<text x="${(x + u) / 2}" y="${(y + v) / 2 - 5}" text-anchor="middle" fill="#314c64" font-size="14" stroke="white" stroke-width="4" paint-order="stroke">${esc(R[p]?.[0] || p)}</text>`;
  }
  for (let a of ids) {
    let [x, y] = pos[a],
      label = (order.length ? order.indexOf(a) + 1 + ". " : "") + name(a);
    svg += `<g onclick="go(tab,'${a}')"><rect x="${x - 117}" y="${y - 20}" width="234" height="40" rx="8" fill="${colors[groups.indexOf(N[a].group)]}" stroke="${path.includes(a) || a === D.last.id ? "#ef7529" : a === X ? "#007668" : "#b8cbd7"}" stroke-width="${a === X || path.includes(a) || a === D.last.id ? 3 : 1}"/><text x="${x}" y="${y + 5}" font-size="${Math.min(16, 380 / label.length)}" text-anchor="middle">${esc(label)}</text></g>`;
  }
  return (
    svg +
    "</svg>" +
    groups
      .map(
        (g, i) =>
          '<small style="background:' +
          colors[i] +
          ';padding:4px">' +
          esc(g) +
          "</small>",
      )
      .join(" ")
  );
}
function sparql(net) {
  let q = net
    ? "SELECT ?role ?process ?object WHERE { ?role e:does ?process . ?process e:makes ?object . } ORDER BY ?role"
    : "SELECT ?run ?psi ?action WHERE { ?run a e:f_Run . ?run e:psi ?psi . ?run e:action ?action . }";
  return sec(
    '<h3>SPARQL · e: &lt;urn:psi:&gt;</h3><textarea id="q">' +
      q +
      "</textarea>" +
      btn("Выполнить SELECT", "query(" + net + ")") +
      '<div id="res"></div>',
  );
}
async function query(net) {
  let [h, ...rows] = await api("query", { net, query: V("q") });
  $("#res").innerHTML = table(h, rows);
}
async function find(op) {
  [order, path] = await api(op, { id: X, target: V("target") });
  full = true;
  group = rel = "";
  draw();
}
const ids = () => keys(N).sort((a, b) => name(a).localeCompare(name(b), "ru")),
  common = () => input("newid", "ID латиницей") + input("title", "Название");
function net() {
  let rows = [],
    u = X;
  while (u) {
    for (let [a, p, b] of D.edges) {
      if (a === u && (u === X || p === "metric"))
        rows.push([R[p][0], name(b), name(u)]);
      if (b === u && u === X) rows.push([R[p][1], name(a), name(u)]);
    }
    u = N[u].parent || N[u].instance;
  }
  let groups = [...new Set(ids().map((x) => N[x].group))],
    rels = keys(R).filter((k) => k !== "example");
  return (
    sec(
      '<div class="split"><h2>Семантическая сеть</h2><span class="tag">' +
        ids().length +
        " понятий · " +
        D.edges.length +
        " связей</span></div>" +
        sel("x", ids(), X, "go(0,this.value)") +
        sel(
          "group",
          ["", ...groups],
          group,
          "group=this.value;order=[];draw()",
          (x) => x || "Все группы",
        ) +
        sel(
          "rel",
          ["", ...keys(R)],
          rel,
          "rel=this.value;order=[];draw()",
          (x) => R[x]?.[0] || "Все связи",
        ) +
        btn(
          full ? "Фрагмент" : "Вся сеть",
          "full=!full;order=[];group=rel='';draw()",
        ) +
        graph(false),
    ) +
    sec(
      "<h3>Путь из «" +
        esc(name(X)) +
        "»</h3>" +
        sel("target", ids(), path.at(-1) || "Train") +
        btn("BFS", "find('BFS')") +
        btn("DFS", "find('DFS')") +
        (order.length
          ? "<p>Путь · " +
            esc(path.map(name).join(" → ") || "нет") +
            "</p>Обход (" +
            order.length +
            ") · " +
            esc(order.join(" → "))
          : "") +
        det(
          "Диагностика · " + D.errors.length,
          esc(D.errors.join(", ") || "Ошибок нет"),
        ),
    ) +
    sec(
      "<h2>" +
        esc(name(X)) +
        "</h2>" +
        esc(N[X].definition) +
        btn("К фрейму", "go(1)") +
        table(["Связь", "Значение", "Источник"], rows),
    ) +
    sec(
      "<h3>Новая связь или понятие</h3>" +
        sel("p", rels, "isA", "", (k) => R[k][0]) +
        sel("par", ids(), X) +
        btn(
          "Связать выбранную вершину",
          "act('link',{id:X,rel:V('p'),parent:V('par')})",
        ) +
        "<hr>" +
        common() +
        sel("g", groups, N[X].group) +
        input("def", "Определение") +
        btn(
          "Добавить понятие",
          "act('node',{id:V('newid'),name:V('title'),group:V('g'),definition:V('def'),rel:V('p'),parent:V('par')})",
          true,
        ) +
        det(
          "Словарь",
          table(
            ["Связь", "Обратная", "Из", "В"],
            entries(R).map(([k, v]) => v),
          ),
        ),
    ) +
    sparql(true)
  );
}
const schema = () => D.cards["f_" + X],
  cls = () => !N[X].instance;
function fields(create) {
  return entries(schema())
    .filter(
      ([k, v]) =>
        v.mode !== "S" &&
        k !== "margin" &&
        (create || !cls() || v.mode === "O"),
    )
    .map(([k, v]) => {
      let id = (create ? "n_" : "e_") + k,
        x = create || v.origin !== "f_" + X ? "" : v.value;
      return (
        "<label>" +
        esc(v.name) +
        (v.required && !["O", "S"].includes(v.mode) ? " *" : "") +
        "<br>" +
        (v.type.startsWith("f_")
          ? sel(
              id,
              ["", ...keys(D.types).filter((i) => D.types[i].includes(v.type))],
              x,
              "",
              (i) => (i ? name(i.slice(2)) : "—"),
            )
          : `<input id="${id}" type="number" step="${v.type === "integer" ? 1 : "any"}" ${v.minimum !== "" ? 'min="' + v.minimum + '"' : ""} ${v.maximum !== "" ? 'max="' + v.maximum + '"' : ""} value="${esc(x)}" placeholder="${esc(v.value || k)}">`) +
        "</label>"
      );
    })
    .join("");
}
function values(prefix) {
  return Object.fromEntries(
    [...document.querySelectorAll('[id^="' + prefix + '"]')]
      .map((e) => [e.id.slice(2), e.value])
      .filter(
        ([k, v]) =>
          v !== "" || (prefix === "e_" && schema()[k].origin === "f_" + X),
      ),
  );
}
function tree(x = "") {
  return ids()
    .filter((i) => !N[i].instance && N[i].parent === x && D.cards["f_" + i])
    .map(
      (i) =>
        '<div style="padding-left:16px">' +
        btn(name(i), "go(1,'" + i + "')", i === X) +
        tree(i) +
        "</div>",
    )
    .join("");
}
function frames() {
  let c = schema(),
    n = N[X];
  if (!c) return sec(btn("Создать фрейм", "act('mirror',{id:X})"));
  let rows = entries(c).map(([k, v]) => [
    v.name,
    v.value || "—",
    v.type,
    v.mode,
    v.origin || "ввод",
    v.demon,
  ]);
  return (
    sec(
      '<div class="split"><h2>Фреймы</h2>' +
        btn("В сеть", "go(0)") +
        "</div>" +
        sel("x", ids(), X, "go(1,this.value)") +
        btn(full ? "Фрагмент" : "Весь граф", "full=!full;draw()") +
        det("Дерево AKO", tree()) +
        graph(true),
    ) +
    sec(
      "<h2>" +
        esc(name(X)) +
        " · " +
        esc("f_" + X) +
        "</h2><small>" +
        esc(n.created + " · " + n.author) +
        "</small><p>AKO / тип · " +
        esc((D.types["f_" + X] || [n.parent]).join(" → ")) +
        "</p>" +
        table(
          ["Слот", "Значение", "Тип", "Насл.", "Источник", "Процедура"],
          rows,
        ) +
        (D.logs["f_" + X]
          ? btn("Вычислить запас", "act('need',{id:X})") +
            btn("Объяснить вывод", "go(3)")
          : "") +
        (cls()
          ? "<h3>Экземпляры</h3>" +
            keys(D.types)
              .filter((i) => D.types[i].includes("f_" + X))
              .map((i) => btn(name(i.slice(2)), "go(1,'" + i.slice(2) + "')"))
              .join("")
          : "") +
        "<h3>Изменение</h3>" +
        fields(false) +
        (rows.length
          ? btn(
              "Сохранить слоты",
              "act('edit',{id:X,values:values('e_')})",
              true,
            )
          : "") +
        btn("Удалить", "act('delete',{id:X})"),
    ) +
    (cls()
      ? sec(
          "<h3>Добавить в «" +
            esc(name(X)) +
            "»</h3>" +
            common() +
            "<h3>Экземпляр</h3>" +
            fields(true) +
            btn(
              "Создать экземпляр",
              "act('instance',{id:V('newid'),name:V('title'),parent:X,values:values('n_')})",
              true,
            ) +
            "<h3>Прототип</h3>" +
            sel(
              "child",
              ["", ...ids().filter((i) => N[i].parent === X)],
              "",
              "",
              (i) => (i ? "Перенести · " + name(i) : "Без переноса"),
            ) +
            btn(
              "Создать класс",
              "act('class',{id:V('newid'),name:V('title'),parent:X,child:V('child')})",
            ),
        )
      : "") +
    sparql(false)
  );
}
const choose = () =>
  sel(
    "run",
    keys(D.logs).map((x) => x.slice(2)),
    run,
    "run=this.value;back=null;draw()",
  );
function scenario() {
  let z = D.z,
    h = z.history || [],
    u = z.current,
    l = D.scenes[u],
    visited = h.map((row) => row[0]);
  let box = (i) =>
    '<span style="display:inline-block;padding:10px;border-radius:6px;border:2px ' +
    (u === i
      ? "solid #e58928;background:#fff2dc"
      : visited.includes(i)
        ? "solid #88c5af;background:#deefe9"
        : z.next === i
          ? "solid #007668"
          : "dashed #b0bfce") +
    '">' +
    esc(D.scenes[i][0]) +
    "</span>";
  return (
    sec(
      "<h2>Сценарии</h2>Мониторинг · " +
        choose() +
        btn("Запустить", "act('start',{id:run})", true) +
        btn("Сбросить", "act('reset')") +
        "<p></p><center>" +
        ["sLoad", "sAlign", "sScore", "sChoose"].map(box).join(" → ") +
        "<br>╱　　　 ↓ 　　　╲<br>" +
        D.scenes.sChoose[4].map(box).join("　") +
        "<br>╲　　　 ↓ 　　　╱<br>" +
        box("sRecord") +
        "</center>",
    ) +
    (z.id
      ? sec(
          "<h3>" +
            esc(name(z.run.slice(2)) + " · " + z.id) +
            "</h3>" +
            (l
              ? "<p>" +
                esc(l[1] + " → " + l[2]) +
                '</p><p class="tag">' +
                esc(
                  z.slot +
                    " = " +
                    (z.value || "нет данных") +
                    " · " +
                    z.rule +
                    " → " +
                    (D.scenes[z.next]?.[0] || "Конец"),
                ) +
                "</p><br>" +
                (z.slot === "force"
                  ? "Принудительное обучение? " +
                    sel("answer", ["0", "1"], z.value, "", (x) =>
                      +x ? "Да" : "Нет",
                    )
                  : "") +
                btn("Один шаг", "act('step',{answer:V('answer')})", true) +
                btn("До конца", "act('finish',{answer:V('answer')})") +
                btn("К опыту", "go(1,D.z.run.slice(2))")
              : "Завершено") +
            table(["Сцена", "Слот", "Правило", "Переход", "Демоны"], h),
        )
      : "") +
    sec(
      table(
        ["Сцена", "Предусловие", "Действие", "Результат", "Переход"],
        Object.values(D.scenes),
      ),
    )
  );
}
async function prove() {
  let [slot, value] = V("goal").split("=");
  back = {
    ...(await api("back", { id: run, slot, value })),
    goal: slot + "=" + value,
  };
  draw();
}
async function answer() {
  let g = back.goal;
  await act("edit", { id: run, values: { [back.ask[0]]: V("ans") } });
  $("#goal").value = g;
  await prove();
}
function save() {
  let a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([
      JSON.stringify(
        { run, forward: D.logs["f_" + run], back, scenario: D.z },
        null,
        2,
      ),
    ]),
  );
  a.download = "trace.json";
  a.click();
}
function rules() {
  if (!run) return sec("Создайте экземпляр класса «Опыт» во фреймах.");
  let v = D.rules[rule],
    log = D.logs["f_" + run],
    action = log.find((a) => a.result.startsWith("action=")),
    actions = {
      Keep: "Аналитику сохранить веса и сверить архив",
      Train: "Инженеру назначить переобучение",
      Stop: "Инженеру проверить временную границу",
    };
  let goals = [
    ...new Set(
      Object.values(D.rules)
        .map((a) => a[2].match(/e:(\w+) "(\w+)"/))
        .filter(Boolean)
        .map((m) => m[1] + "=" + m[2]),
    ),
  ];
  return (
    sec(
      "<h2>Правила и вывод</h2>" +
        choose() +
        btn("Прямой вывод", "act('infer',{id:run})", true) +
        btn("Скачать трассу", "save()") +
        "<p></p><h3>" +
        esc(
          action
            ? actions[action.result.split("=")[1]] || action.result
            : "Нет решения",
        ) +
        "</h3>" +
        esc(action?.rule + " · " + action?.facts.join(", ")) +
        det(
          "Как получено? " + log.length + " циклов",
          table(
            ["Выбор", "Кандидаты", "Факты", "Результат"],
            log.map((a) => [a.rule, a.agenda, a.facts, a.result]),
          ),
        ),
    ) +
    sec(
      "<h3>Обратный вывод</h3>" +
        sel("goal", goals, back?.goal || "action=Train", "", (x) => x) +
        btn("Проверить", "prove()") +
        (back
          ? "<strong>" +
            back.answer +
            "</strong>" +
            (back.ask.length
              ? "<p>Для проверки " +
                esc(back.goal) +
                " укажите " +
                esc(back.ask[0]) +
                " (0 или 1)</p>" +
                input("ans", "Значение") +
                btn("Ответить", "answer()")
              : "") +
            "<pre>" +
            esc(back.trace.join("\n")) +
            "</pre>"
          : ""),
    ) +
    sec(
      "<h3>Редактор продукций</h3>" +
        sel("rule", keys(D.rules), rule, "rule=this.value;draw()", (x) => x) +
        " Q · " +
        esc(v[3]) +
        "　P · " +
        esc(v[4]) +
        "　N · " +
        esc(v[5]) +
        "<br>" +
        input("rid", "Новый ID", rule) +
        sel(
          "src",
          ids().filter((x) => N[x].group === "Нормы"),
          v[1],
        ) +
        " Приоритет " +
        input("pr", "Приоритет", v[0]) +
        '<textarea id="code">' +
        esc(v[2]) +
        "</textarea>" +
        btn(
          "Записать правило",
          "act('rule',{id:V('rid'),priority:V('pr'),source:V('src'),query:V('code')})",
          true,
        ) +
        "<small> Новый ID создаёт продукцию. Существующий заменяет её.</small>",
    ) +
    sec(
      table(
        ["Имя", "Q", "Приоритет", "Источник", "Ядро"],
        entries(D.rules).map(([i, v]) => [i, v[3], v[0], name(v[1]), v[2]]),
      ),
    )
  );
}
function draw() {
  $("header").innerHTML =
    "<b>PSI / База знаний</b>" +
    ["Сеть", "Фреймы", "Сценарии", "Правила и вывод"]
      .map((x, i) => btn(x, "go(" + i + ")", tab === i))
      .join("");
  $("aside").innerHTML = panel();
  $("article").innerHTML = [net, frames, scenario, rules][tab]();
}
act("state");
