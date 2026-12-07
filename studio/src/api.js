import { pyInvoke } from "tauri-plugin-pytauri-api";
import { open, save } from "@tauri-apps/plugin-dialog";
export const call = (method, args = {}) =>
  pyInvoke("workbench", { method, args });
export const choose = (title, extensions, directory = false) =>
  open({
    title,
    multiple: false,
    directory,
    filters: extensions ? [{ name: title, extensions }] : [],
  });
export const saveJson = () =>
  save({
    title: "Export recipe",
    filters: [{ name: "JSON recipe", extensions: ["json"] }],
  });
export const resolved = (value) =>
  typeof value === "object" && value !== null && "value" in value
    ? value.value
    : value;
export const pretty = (text) => String(text || "").replaceAll("_", " ");
export const structureFiles = ["pdb", "ent", "cif", "mmcif", "map", "mrc"];
