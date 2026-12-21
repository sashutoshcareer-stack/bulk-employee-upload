"use strict";

const byId = (id) => document.getElementById(id);
const format = (number) => number.toLocaleString("en-US");

function node(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  return item;
}

async function request(url, options) {
  if (window.interviewDemo) return window.interviewDemo.request(url, options);
  const response = await fetch(url, options);
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    if (response.status === 413) throw new Error("Maximum file size is 16 MiB.");
    throw new Error(
      typeof data?.detail === "string" ? data.detail : "Request failed. Please retry.",
    );
  }
  return data;
}

const dialog = byId("modal");
function showDialog(title, ...content) {
  byId("modal-title").textContent = title;
  byId("details").replaceChildren(...content);
  dialog.showModal();
}

byId("guide").onclick = () =>
  showDialog("Import guide", byId("instructions").content.cloneNode(true));
byId("close").onclick = () => dialog.close();

const fullName = (employee) => employee.first_name + " " + employee.last_name;
const colors = ["violet", "aqua", "rose", "blue", "gold", "indigo"];
function avatar(employee) {
  const initials = [...employee.first_name][0] + [...employee.last_name][0];
  const color = colors[employee.first_name.codePointAt(0) % colors.length];
  const item = node("span", initials.toUpperCase(), "avatar " + color);
  item.setAttribute("aria-hidden", "true");
  return item;
}

function badge(department) {
  const hue = [...department].reduce((sum, letter) => sum + letter.codePointAt(0), 0);
  const item = node("span", department, "badge " + colors[hue % colors.length]);
  item.title = department;
  return item;
}

function showEmployee(employee) {
  const identity = node("div", undefined, "identity");
  identity.append(avatar(employee), node("strong", fullName(employee)));
  const fields = node("dl");
  for (const [label, value] of [
    ["Department", employee.department],
    ["Designation", employee.designation],
    ["Email", employee.email],
    ["Mobile", employee.mobile],
    ["Joined", employee.date_of_joining],
    ["Birth date", employee.dob],
    ["Gender", employee.gender],
  ]) {
    fields.append(node("dt", label), node("dd", value || "—"));
  }
  showDialog("Employee details", identity, fields);
}

function employeeButton(employee, grid) {
  const button = node("button", undefined, grid ? "card" : "person");
  button.setAttribute("aria-label", "View details for " + fullName(employee));
  button.onclick = () => showEmployee(employee);
  const name = node("span", fullName(employee), "name");
  const email = node("small", employee.email || "—");
  button.append(avatar(employee));
  if (grid) {
    button.append(name, node("span", employee.designation), badge(employee.department), email);
  } else {
    const labels = node("span");
    labels.append(name, email);
    button.append(labels);
  }
  return button;
}

function addRow(employee) {
  const row = byId("employees").insertRow();
  const button = employeeButton(employee, false);
  row.insertCell().append(button);
  row.insertCell().append(badge(employee.department));
  for (const value of [employee.designation, employee.mobile, employee.date_of_joining]) {
    row.insertCell().textContent = value;
  }
  row.insertCell().append(byId("arrow").content.cloneNode(true));
  row.onclick = (event) => {
    if (!button.contains(event.target) && !window.getSelection().toString()) button.click();
  };
}

let grid = false;
let currentPage = 1;
let latestRequest = 0;
let items = [];
const search = byId("search");
const department = byId("department");

function render() {
  byId("list").setAttribute("aria-pressed", String(!grid));
  byId("grid").setAttribute("aria-pressed", String(grid));
  byId("cards").hidden = !grid;
  document.querySelector("table").hidden = grid;
  byId("cards").replaceChildren();
  byId("employees").replaceChildren();
  if (grid) {
    byId("cards").append(...items.map((employee) => employeeButton(employee, true)));
  } else {
    items.forEach(addRow);
  }
}

async function loadDepartments() {
  try {
    const names = await request("/api/departments");
    const selected = department.value;
    department.replaceChildren(
      new Option("All departments", ""),
      ...names.map((name) => new Option(name, name)),
    );
    department.value = names.includes(selected) ? selected : "";
    department.parentElement.hidden = false;
  } catch {
    department.parentElement.hidden = !department.value;
  }
}

async function browse(page) {
  const id = ++latestRequest;
  const params = new URLSearchParams({ page, q: search.value.trim(), size: 12 });
  if (department.value) params.set("department", department.value);
  byId("directory").setAttribute("aria-busy", "true");
  try {
    const data = await request("/api/employees?" + params);
    if (id !== latestRequest) return;
    currentPage = page;
    items = data.items;
    render();
    byId("count").textContent = format(data.total);
    const start = (page - 1) * data.size;
    byId("page").textContent = data.total
      ? format(start + 1) + "–" + format(start + items.length) + " of " + format(data.total)
      : "0 employees";
    byId("prev").disabled = page === 1;
    byId("next").disabled = start + items.length >= data.total;
    byId("notice").hidden = data.total > 0;
    byId("message").textContent = "No matching employees";
    byId("reset").textContent = "Clear filters";
    byId("reset").hidden = false;
    byId("reset").onclick = () => {
      department.value = "";
      search.value = "";
      browse(1);
      search.focus();
    };
  } catch {
    if (id !== latestRequest) return;
    items = [];
    render();
    byId("count").textContent = "";
    byId("page").textContent = "";
    byId("prev").disabled = byId("next").disabled = true;
    byId("notice").hidden = byId("reset").hidden = false;
    byId("message").textContent = "Could not load employees.";
    byId("reset").textContent = "Try again";
    byId("reset").onclick = () => browse(page);
  } finally {
    if (id === latestRequest) byId("directory").removeAttribute("aria-busy");
  }
}

let debounce;
search.oninput = () => {
  clearTimeout(debounce);
  debounce = setTimeout(() => browse(1), 220);
};
department.onchange = () => browse(1);
for (const view of ["grid", "list"]) {
  byId(view).onclick = () => {
    grid = view === "grid";
    render();
  };
}
function changePage(offset) {
  browse(currentPage + offset);
  document.querySelector(".tools").scrollIntoView({ block: "nearest" });
}
byId("prev").onclick = () => changePage(-1);
byId("next").onclick = () => changePage(1);
loadDepartments();
browse(1);
