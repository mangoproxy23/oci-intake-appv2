import fs from "node:fs/promises";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const sourceDir = "/Users/cwegenek/Documents/Fanuc";
const outputDir = path.resolve("outputs/fanuc-inventory");
const archiveNames = [
  "HQEBSDBP01_aix_inventory_20260818_094623.tar.gz",
  "HQEBSAPPP01_aix_inventory_20260818_094837.tar.gz",
  "HQEBSAPPP02_aix_inventory_20260831_094534.tar.gz",
];

function archiveFolder(archive) { return archive.replace(/\.tar\.gz$/, ""); }
function extract(archive, file) {
  return execFileSync("tar", ["-xOzf", path.join(sourceDir, archive), `${archiveFolder(archive)}/${file}`], { encoding: "utf8" }).replace(/\r/g, "");
}
function parseSummary(text) {
  const fields = text.trim().match(/(?:"[^"]*"|[^,])+/g).map((value) => value.replace(/^"|"$/g, ""));
  const [host, osVersion, lpar, serial, model, cpus, ramMb] = fields;
  return { host, osVersion, lpar, serial, model, cpus: Number(cpus), ramMb: Number(ramMb) };
}
function parseDisks(host, text) {
  const collected = text.match(/^Collected:\s*(.+)$/m)?.[1] ?? "";
  const lines = text.split("\n").slice(3).filter(Boolean);
  const rows = [];
  for (const line of lines) {
    const match = line.match(/^(.+?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+)%\s+(\d+)\s+(\d+)%\s+(.+)$/);
    if (!match) continue;
    const [, filesystem, capacityGb, freeGb, usedPct, inodesUsed, inodesPct, mount] = match;
    const capacity = Number(capacityGb), free = Number(freeGb);
    rows.push([host, collected, filesystem, mount, capacity, free, capacity - free, Number(usedPct) / 100, Number(inodesUsed), Number(inodesPct) / 100, filesystem.startsWith("/dev/") ? "Local" : "Network"]);
  }
  return rows;
}
function parseDatabases(host, text) {
  const instances = [...text.matchAll(/ora_pmon_([^\s]+)/g)].map((match) => match[1]);
  const versions = [...text.matchAll(/\/product\/(\d+(?:\.\d+)+)(?:\/[^\s]*)?\/bin\/tnslsnr/g)].map((match) => match[1]);
  const uniqueInstances = [...new Set(instances)];
  const uniqueVersions = [...new Set(versions.map((version) => version.split(".").length > 3 ? version.replace(/\.0$/, "") : version))];
  return { host, instances: uniqueInstances, versions: uniqueVersions, summary: uniqueInstances.length ? `Oracle Database 19c (${uniqueVersions.join(", ") || "version not reported"})` : "No database instance detected" };
}

const servers = [];
const diskRows = [];
const databaseRows = [];
for (const archive of archiveNames) {
  const server = parseSummary(extract(archive, "summary.csv"));
  const disks = parseDisks(server.host, extract(archive, "disk_usage.txt"));
  const database = parseDatabases(server.host, extract(archive, "processes.txt"));
  const local = disks.filter((row) => row[10] === "Local");
  const all = disks;
  const sum = (rows, col) => rows.reduce((total, row) => total + row[col], 0);
  servers.push([
    server.host, server.osVersion, server.lpar, server.model, server.serial, database.summary, server.cpus, server.ramMb, server.ramMb / 1024,
    sum(local, 4), sum(local, 5), sum(local, 6), sum(local, 6) / sum(local, 4),
    sum(all, 4), sum(all, 5), sum(all, 6), sum(all, 6) / sum(all, 4),
  ]);
  database.instances.forEach((instance) => databaseRows.push([server.host, instance, database.versions.join(", ") || "Not reported", "processes.txt: ora_pmon and tnslsnr path"]));
  diskRows.push(...disks);
}

const workbook = Workbook.create();
const summary = workbook.worksheets.add("VM Summary");
summary.showGridLines = false;
summary.getRange("A1:Q1").merge();
summary.getRange("A1").values = [["FANUC AIX VM Capacity Summary"]];
summary.getRange("A3:B6").values = [["VM count", servers.length], ["Total CPUs", servers.reduce((sum, r) => sum + r[6], 0)], ["Total RAM (GB)", servers.reduce((sum, r) => sum + r[8], 0)], ["Data basis", "AIX inventory archives collected August 2026"]];
const headers = ["VM", "AIX OS Version", "LPAR", "System Model", "Machine Serial", "Database Version", "CPUs", "RAM (MB)", "RAM (GB)", "Local Capacity (GB)", "Local Free (GB)", "Local Used (GB)", "Local Used %", "All Mounts Capacity (GB)", "All Mounts Free (GB)", "All Mounts Used (GB)", "All Mounts Used %"];
summary.getRange("A8:Q8").values = [headers];
summary.getRangeByIndexes(8, 0, servers.length, headers.length).values = servers;
summary.getRange("A13:Q13").merge();
summary.getRange("A13").values = [["Local includes /dev/* filesystems only. All Mounts includes network-mounted filesystems reported by df -g; use Local Used for VM-attached storage usage."]];

const detail = workbook.worksheets.add("Disk Detail");
detail.getRange("A1:K1").values = [["VM", "Collected", "Filesystem", "Mount Point", "Capacity (GB)", "Free (GB)", "Used (GB)", "Used %", "Inodes Used", "Inodes Used %", "Storage Type"]];
detail.getRangeByIndexes(1, 0, diskRows.length, 11).values = diskRows;

const databaseSheet = workbook.worksheets.add("Database Versions");
databaseSheet.getRange("A1:D1").values = [["Database Host", "Database Instance", "Oracle Database Version", "Evidence"]];
databaseSheet.getRangeByIndexes(1, 0, databaseRows.length, 4).values = databaseRows;

const sources = workbook.worksheets.add("Sources");
sources.getRange("A1:C1").values = [["Archive", "Extracted File", "Purpose"]];
sources.getRange("A2:C7").values = archiveNames.flatMap((archive) => [[archive, "summary.csv", "VM identity, AIX version, CPU count, and RAM"], [archive, "disk_usage.txt", "Filesystem capacity, free space, and calculated usage"]]);

const raw = workbook.worksheets.add("Full Command Output");
raw.getRange("A1:D1").values = [["VM", "Source File", "Line #", "Original Text"]];
const rawRows = [];
for (const archive of archiveNames) {
  const host = parseSummary(extract(archive, "summary.csv")).host;
  const files = execFileSync("tar", ["-tzf", path.join(sourceDir, archive)], { encoding: "utf8" }).split("\n").filter((entry) => entry.endsWith(".txt"));
  for (const entry of files) {
    const fileName = path.basename(entry);
    const content = execFileSync("tar", ["-xOzf", path.join(sourceDir, archive), entry], { encoding: "utf8", maxBuffer: 80 * 1024 * 1024 }).replace(/\r/g, "");
    content.split("\n").forEach((line, index) => rawRows.push([host, fileName, index + 1, line.startsWith("=") ? `'${line}` : line]));
  }
}
raw.getRangeByIndexes(1, 0, rawRows.length, 4).values = rawRows;

const title = { fill: "#1F4E78", font: { bold: true, color: "#FFFFFF", size: 16 }, horizontalAlignment: "center", verticalAlignment: "center" };
const header = { fill: "#D9EAF7", font: { bold: true, color: "#1F1F1F" }, wrapText: true, verticalAlignment: "center", borders: { preset: "outside", style: "thin", color: "#9EADBA" } };
summary.getRange("A1:Q1").format = title;
summary.getRange("A3:A6").format = { font: { bold: true }, fill: "#EAF2F8" };
summary.getRange("A8:Q8").format = header;
summary.getRange("A13:Q13").format = { fill: "#FFF2CC", wrapText: true, font: { italic: true } };
summary.getRange("G9:G11").format.numberFormat = "#,##0";
summary.getRange("H9:P11").format.numberFormat = "#,##0.0";
summary.getRange("M9:M11").format.numberFormat = "0.0%";
summary.getRange("Q9:Q11").format.numberFormat = "0.0%";
summary.getRange("A1:Q13").format.autofitColumns();
summary.getRange("A1:Q13").format.autofitRows();
summary.getRange("A1:A13").format.columnWidth = 16;
summary.getRange("B1:B13").format.columnWidth = 17;
summary.getRange("C1:C13").format.columnWidth = 18;
summary.getRange("D1:E13").format.columnWidth = 18;
summary.getRange("F1:F13").format.columnWidth = 28;
summary.getRange("G1:G13").format.columnWidth = 9;
summary.getRange("H1:I13").format.columnWidth = 13;
summary.getRange("J1:Q13").format.columnWidth = 17;
summary.getRange("A8:Q11").format.wrapText = true;
summary.getRange("A8:Q8").format.rowHeight = 34;
summary.getRange("A13").format.rowHeight = 34;
summary.freezePanes.freezeRows(8);

detail.getRange("A1:K1").format = header;
detail.getRange(`E2:G${diskRows.length + 1}`).format.numberFormat = "#,##0.00";
detail.getRange(`H2:H${diskRows.length + 1}`).format.numberFormat = "0.0%";
detail.getRange(`J2:J${diskRows.length + 1}`).format.numberFormat = "0.0%";
detail.getUsedRange().format.autofitColumns();
detail.getRange(`D1:D${diskRows.length + 1}`).format.columnWidth = 28;
detail.freezePanes.freezeRows(1);
databaseSheet.getRange("A1:D1").format = header;
databaseSheet.getUsedRange().format.autofitColumns();
databaseSheet.getRange("D1:D10").format.columnWidth = 38;
databaseSheet.freezePanes.freezeRows(1);
sources.getRange("A1:C1").format = header;
sources.getUsedRange().format.autofitColumns();
sources.getRange("A1:C7").format.wrapText = true;
sources.freezePanes.freezeRows(1);
raw.getRange("A1:D1").format = header;
raw.getRange(`A1:D${rawRows.length + 1}`).format.autofitRows();
raw.getRange(`A1:A${rawRows.length + 1}`).format.columnWidth = 16;
raw.getRange(`B1:B${rawRows.length + 1}`).format.columnWidth = 20;
raw.getRange(`C1:C${rawRows.length + 1}`).format.columnWidth = 9;
raw.getRange(`D1:D${rawRows.length + 1}`).format.columnWidth = 90;
raw.getRange(`D1:D${rawRows.length + 1}`).format.wrapText = true;
raw.freezePanes.freezeRows(1);

await fs.mkdir(outputDir, { recursive: true });
const file = await SpreadsheetFile.exportXlsx(workbook);
const outputPath = path.join(outputDir, "fanuc_aix_vm_capacity.xlsx");
await file.save(outputPath);
const overviewCheck = await workbook.inspect({ kind: "table", range: "VM Summary!A1:Q13", include: "values,formulas", tableMaxRows: 15, tableMaxCols: 17 });
const errorScan = await workbook.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A", options: { useRegex: true, maxResults: 50 }, summary: "final formula error scan" });
const render = await workbook.render({ sheetName: "VM Summary", range: "A1:Q13", scale: 1.2, format: "png" });
await fs.writeFile(path.join(outputDir, "vm-summary.png"), new Uint8Array(await render.arrayBuffer()));
console.log(JSON.stringify({ outputPath, serverCount: servers.length, diskRows: diskRows.length, rawRows: rawRows.length, overviewCheck: overviewCheck.ndjson, errorScan: errorScan.ndjson }, null, 2));
