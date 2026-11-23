import { useEditor, EditorContent, useEditorState } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { useEffect, useState } from "react";
import { cleanHTML } from "./richtext";
export default function SmartEditor({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const [link, setLink] = useState(""); const [linkError, setLinkError] = useState("");
  const editor = useEditor({
    extensions: [StarterKit.configure({ link: { openOnClick: false, protocols: ["http", "https", "mailto"] }, heading: { levels: [1, 2, 3] } })],
    content: cleanHTML(value), onUpdate: ({ editor }) => onChange(editor.getHTML()),
    editorProps: { attributes: { "aria-label": "Discussion content", class: "smart-editor", role: "textbox", "aria-multiline": "true" } },
  });
  const active = useEditorState({ editor, selector: ({ editor }) => ({ bold: editor?.isActive("bold"), italic: editor?.isActive("italic"), underline: editor?.isActive("underline"), heading: editor?.isActive("heading"), bullet: editor?.isActive("bulletList"), ordered: editor?.isActive("orderedList") }) });
  useEffect(() => { if (editor && editor.getHTML() !== value) editor.commands.setContent(cleanHTML(value), { emitUpdate: false }); }, [editor, value]);
  if (!editor) return null;
  function applyLink() {
    if (!/^(https?:\/\/|mailto:)/i.test(link.trim())) { setLinkError("Use a full https://, http:// or mailto: address."); return; }
    editor?.chain().focus().extendMarkRange("link").setLink({ href: link.trim() }).run(); setLinkError(""); setLink("");
  }
  return <div><div className="actions" role="toolbar" aria-label="Text formatting">
    <button type="button" aria-pressed={active?.bold} onClick={() => editor.chain().focus().toggleBold().run()}>Bold</button>
    <button type="button" aria-pressed={active?.italic} onClick={() => editor.chain().focus().toggleItalic().run()}>Italic</button>
    <button type="button" aria-pressed={active?.underline} onClick={() => editor.chain().focus().toggleUnderline().run()}>Underline</button>
    <button type="button" aria-pressed={active?.heading} onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}>Heading</button>
    <button type="button" aria-pressed={active?.bullet} onClick={() => editor.chain().focus().toggleBulletList().run()}>Bullets</button>
    <button type="button" aria-pressed={active?.ordered} onClick={() => editor.chain().focus().toggleOrderedList().run()}>Numbers</button>
  </div><EditorContent editor={editor} /><div className="actions"><input aria-label="Link address" placeholder="https://example.com" value={link} onChange={e => setLink(e.target.value)} /><button type="button" onClick={applyLink}>Add link</button><button type="button" onClick={() => editor.chain().focus().unsetLink().run()}>Remove link</button></div>{linkError && <p role="alert">{linkError}</p>}</div>;
}
