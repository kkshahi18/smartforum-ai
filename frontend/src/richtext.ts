import DOMPurify from "dompurify";
export function cleanHTML(value: string) {
  return DOMPurify.sanitize(value, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "u", "s", "h1", "h2", "h3", "ul", "ol", "li", "a", "blockquote", "pre", "code", "hr"],
    ALLOWED_ATTR: ["href", "title", "rel"],
  });
}
export function plainToHTML(value: string) {
  const element = document.createElement("div"); element.textContent = value;
  return `<p>${element.innerHTML.replace(/\n/g, "<br>")}</p>`;
}
export function htmlToPlain(value: string) {
  const element = document.createElement("div");
  element.innerHTML = cleanHTML(value).replace(/<\/(p|h[1-3]|li|blockquote|pre)>/g, "\n").replace(/<br\s*\/?\s*>/g, "\n");
  return element.textContent || "";
}
