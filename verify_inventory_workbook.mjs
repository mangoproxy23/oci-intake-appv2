import fs from "node:fs/promises";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const input = await FileBlob.load("outputs/fanuc-inventory/fanuc_aix_vm_capacity.xlsx");
const workbook = await SpreadsheetFile.importXlsx(input);
for (const sheetName of ["VM Summary", "Disk Detail", "Database Versions", "Sources", "Full Command Output"]) {
  const image = await workbook.render({ sheetName, range: sheetName === "Full Command Output" ? "A1:D30" : undefined, autoCrop: "all", scale: 1, format: "png" });
  await fs.writeFile(`outputs/fanuc-inventory/${sheetName.toLowerCase().replaceAll(" ", "-")}-verify.png`, new Uint8Array(await image.arrayBuffer()));
}
const summary = await workbook.inspect({ kind: "table", range: "VM Summary!A8:Q11", include: "values,formulas", tableMaxRows: 5, tableMaxCols: 17 });
const errors = await workbook.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!", options: { useRegex: true, maxResults: 50 }, summary: "final formula error scan" });
console.log(summary.ndjson);
console.log(errors.ndjson);
