"use strict";

const drop = byId("drop");
const picker = byId("file");
const progress = byId("progress");
const limits = byId("limits").textContent;
const promptText = byId("status").textContent;
let selectedFile;
let currentUpload;
let busy = false;

function displayImport(state, title, message, hint = "") {
  busy = state === "processing" || state === "offline";
  drop.classList.toggle("error", ["invalid", "failed", "offline"].includes(state));
  byId("import-title").textContent = title;
  byId("status").textContent = message;
  byId("limits").textContent = hint;
  byId("limits").hidden = !hint;
  byId("choose").hidden = busy;
  byId("choice-label").textContent = state === "ready" ? "Replace" : "Choose file";
  byId("choose").classList.toggle("primary", state !== "ready");
  byId("remove").hidden = byId("submit").hidden = state !== "ready";
  byId("retry").hidden = state !== "offline";
  byId("report").hidden = state !== "completed";
  progress.hidden = state !== "processing";
}

function selectFile(files) {
  if (busy || !files.length) return;
  const file = files[0];
  selectedFile = null;
  let error;
  if (files.length !== 1) error = "Choose one file at a time.";
  else if (!/\.csv$/i.test(file.name)) error = "Choose a file with a .csv extension.";
  else if (file.name.length > 255) error = "Use a filename of 255 characters or fewer.";
  else if (!file.size) error = "This file is empty. Choose a CSV with employee rows.";
  else if (file.size > 16 * 1024 * 1024) error = "The file exceeds the 16 MiB limit.";
  if (error) {
    displayImport("invalid", "Check your file", error, file.name);
    return;
  }
  selectedFile = file;
  const size =
    file.size < 1024
      ? file.size + " bytes"
      : file.size < 1048576
        ? (file.size / 1024).toFixed(1) + " KiB"
        : (file.size / 1048576).toFixed(2) + " MiB";
  displayImport(
    "ready",
    file.name,
    size + " · Ready to import",
    "Existing employees will be skipped.",
  );
}

byId("choose").onclick = () => picker.click();
picker.onchange = () => {
  selectFile(picker.files);
  picker.value = "";
};
byId("remove").onclick = () => {
  selectedFile = null;
  displayImport("idle", "Import employees", promptText, limits);
  byId("choose").focus();
};

drop.ondragover = (event) => {
  event.preventDefault();
  if (!busy) drop.classList.add("drag");
};
drop.ondragleave = (event) => {
  if (!drop.contains(event.relatedTarget)) drop.classList.remove("drag");
};
drop.ondrop = (event) => {
  event.preventDefault();
  drop.classList.remove("drag");
  selectFile(event.dataTransfer.files);
};

async function poll() {
  try {
    const data = await request(currentUpload);
    if (data.total) {
      progress.max = data.total;
      progress.value = data.processed;
    }
    const summary = [
      format(data.inserted) + " added",
      format(data.duplicate) + " duplicates",
      format(data.rejected) + " rejected",
    ].join(" · ");
    if (["queued", "processing"].includes(data.status)) {
      const label = data.total
        ? format(data.processed) + " of " + format(data.total) + " processed"
        : "Checking CSV…";
      displayImport("processing", label, data.filename, data.total ? summary : "");
      setTimeout(poll, 750);
      return;
    }
    if (data.status === "completed") {
      byId("report").href = data.reportUrl || currentUpload + "/errors.csv";
      displayImport(
        "completed",
        "Import complete",
        summary,
        data.filename + " · " + format(data.processed) + " processed",
      );
    } else {
      displayImport("failed", "Import failed", data.message, data.filename);
    }
    loadDepartments();
    browse(1);
  } catch {
    displayImport(
      "offline",
      "Status unavailable",
      "Check the import status again before submitting another file.",
    );
  }
}

byId("retry").onclick = () => {
  displayImport("processing", "Checking status…", selectedFile.name);
  poll();
};

byId("submit").onclick = async () => {
  if (!selectedFile || busy) return;
  const body = new FormData();
  body.append("file", selectedFile);
  progress.removeAttribute("value");
  displayImport("processing", "Uploading CSV…", selectedFile.name);
  try {
    const job = await request("/api/uploads", { method: "POST", body });
    currentUpload = "/api/uploads/" + job.id;
    poll();
  } catch (error) {
    displayImport("failed", "Upload failed", error.message, selectedFile.name);
  }
};
