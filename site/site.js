// Extras only: the page is complete without this file.
const texts = {
  en: {
    copy: "Copy", copied: "Copied", many: (n) => `${n} entries match`, fresh: "enters a new one",
    search: (words) => `searches for ${words}`, none: "No entry. The program then searches your books.",
  },
  de: {
    copy: "Kopieren", copied: "Kopiert", many: (n) => `${n} Einträge passen`, fresh: "erfasst einen neuen Eintrag",
    search: (words) => `sucht nach ${words}`, none: "Kein Eintrag. Das Programm durchsucht dann die Bücher.",
  },
}[document.documentElement.lang];

for (const line of document.querySelectorAll(".command")) {
  const button = Object.assign(document.createElement("button"), { type: "button", textContent: texts.copy });
  button.addEventListener("click", async () => {
    await navigator.clipboard.writeText(line.querySelector("code").textContent);
    button.textContent = texts.copied;
    setTimeout(() => { button.textContent = texts.copy; }, 2000);
  });
  line.append(button);
}

const form = document.querySelector(".prompt");
const [input, output] = form.querySelectorAll("input, output");
const panels = document.querySelector(".panels");
const entries = [...panels.querySelectorAll(".entries li")];

// like the main menu of the program: a number, a number with a search word or "+", or a word
function choose() {
  const typed = input.value.trim();
  const [, number, rest] = typed.match(/^(\d+\.\d+)(\+|\s.*)?$/) ?? [];
  const word = typed.toLowerCase();
  const hits = entries.filter((entry) => typed && (number
    ? entry.dataset.n === number
    : entry.dataset.n.startsWith(word) || entry.lastElementChild.textContent.toLowerCase().includes(word)));
  for (const entry of entries) entry.classList.toggle("hit", hits.includes(entry));
  panels.classList.toggle("searching", hits.length > 0);
  const extra = rest === "+" ? texts.fresh : rest?.trim() && texts.search(rest.trim());
  output.textContent = !typed ? "" : !hits.length ? texts.none : hits.length > 1 ? texts.many(hits.length)
    : hits[0].textContent + (extra ? `, ${extra}` : "");
  return hits;
}

form.hidden = false;
input.addEventListener("input", choose);
form.addEventListener("submit", (event) => {
  event.preventDefault();
  choose()[0]?.scrollIntoView({ block: "center" });
});

// F2 switches the language, as in the program
addEventListener("keydown", (event) => {
  if (event.key === "F2") document.querySelector("[data-key=F2]").click();
});
