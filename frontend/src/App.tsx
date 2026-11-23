import { useEffect, useState } from "react";
import SmartEditor from "./SmartEditor";
import { cleanHTML, htmlToPlain, plainToHTML } from "./richtext";
type Post = { id: number; title: string; content: string; content_format: "plain" | "html"; user_id: number };
type User = { id: number; name: string; role: string };
async function request(path: string, token = "", options: RequestInit = {}) {
  const response = await fetch(path, { ...options, headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) } });
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Please check the fields and try again.");
  return data;
}
export default function App() {
  const [posts, setPosts] = useState<Post[]>([]), [token, setToken] = useState(""), [user, setUser] = useState<User | null>(null);
  const [email, setEmail] = useState(""), [password, setPassword] = useState(""), [name, setName] = useState("");
  const [title, setTitle] = useState(""), [content, setContent] = useState(""), [result, setResult] = useState(""), [error, setError] = useState("");
  const [editing, setEditing] = useState<number | null>(null), [busy, setBusy] = useState(false), [aiBusy, setAiBusy] = useState(false), [aiSource, setAiSource] = useState("");
  async function refresh() { setPosts(await request("/posts")); }
  useEffect(() => { refresh().catch(e => setError(String(e))); }, []);
  async function auth(path: string) {
    setBusy(true); setError("");
    try { const data = await request(path, "", { method: "POST", body: JSON.stringify(path.includes("register") ? { name, email, password } : { email, password }) }); setUser(await request("/auth/me", data.access_token)); setToken(data.access_token); setPassword(""); }
    catch (e) { setError(String(e)); } finally { setBusy(false); }
  }
  function resetEditor() { setEditing(null); setTitle(""); setContent(""); setResult(""); }
  async function publish() {
    setBusy(true); setError("");
    try { await request(editing ? `/posts/${editing}` : "/posts", token, { method: editing ? "PUT" : "POST", body: JSON.stringify({ title, content, content_format: "html" }) }); resetEditor(); await refresh(); }
    catch (e) { setError(String(e)); } finally { setBusy(false); }
  }
  async function ai(action: string) {
    setAiBusy(true); setError(""); setResult(""); setAiSource(content);
    try { const data = await request("/ai/format", token, { method: "POST", body: JSON.stringify({ text: htmlToPlain(content), action }) }); setResult(data.result); }
    catch (e) { setError(String(e)); } finally { setAiBusy(false); }
  }
  async function remove(post: Post) {
    if (!window.confirm("Delete this discussion and all its replies?")) return;
    setBusy(true); setError("");
    try { await request(`/posts/${post.id}`, token, { method: "DELETE" }); if (editing === post.id) resetEditor(); await refresh(); }
    catch (e) { setError(String(e)); } finally { setBusy(false); }
  }
  return <main><header><h1>SmartForum AI</h1><p>Discuss ideas. Improve writing with Gemini AI.</p></header>{error && <p role="alert" className="error">{error}</p>}
    {!token ? <section><h2>Sign in or register</h2><label>Name (for registration)<input autoComplete="name" value={name} onChange={e => setName(e.target.value)} /></label><label>Email<input autoComplete="email" type="email" value={email} onChange={e => setEmail(e.target.value)} /></label><label>Password<input autoComplete="current-password" type="password" value={password} onChange={e => setPassword(e.target.value)} /></label><div className="actions"><button disabled={busy} onClick={() => auth("/auth/login")}>Login</button><button disabled={busy} onClick={() => auth("/auth/register")}>Register</button></div></section> :
    <section><h2>{editing ? "Edit discussion" : "Create discussion"}</h2><p>Signed in as {user?.name}</p><label>Discussion title<input maxLength={200} value={title} onChange={e => setTitle(e.target.value)} /></label><SmartEditor value={content} onChange={setContent} />
    <div className="actions">{["grammar", "rewrite", "summarize", "professional"].map(action => <button disabled={aiBusy || busy || !htmlToPlain(content).trim()} key={action} onClick={() => ai(action)}>{action}</button>)}</div>{aiBusy && <p role="status">Preparing a suggestion…</p>}
    {result && <div className="result"><h3>AI suggestion</h3><p className="plain-content">{result}</p><p>Accepting replaces the draft with this plain-text suggestion.</p>{content !== aiSource && <p>Your draft changed. Reject this suggestion and request a new one.</p>}<button disabled={content !== aiSource} onClick={() => { setContent(plainToHTML(result)); setResult(""); }}>Accept suggestion</button><button onClick={() => setResult("")}>Reject suggestion</button></div>}
    <div className="actions"><button disabled={busy || aiBusy} onClick={publish}>{editing ? "Save changes" : "Publish discussion"}</button>{editing && <button disabled={aiBusy} onClick={resetEditor}>Cancel editing</button>}<button disabled={aiBusy} className="secondary" onClick={() => { setToken(""); setUser(null); resetEditor(); }}>Log out</button></div></section>}
    <section><h2>Recent discussions</h2>{posts.length === 0 ? <p>No posts yet. Create the first discussion.</p> : posts.map(post => <article key={post.id}><h3>{post.title}</h3>{post.content_format === "html" ? <div className="rich-content" dangerouslySetInnerHTML={{ __html: cleanHTML(post.content) }} /> : <p className="plain-content">{post.content}</p>}
    {user && (user.id === post.user_id || ["admin", "moderator"].includes(user.role)) && <div className="actions"><button disabled={aiBusy || busy} onClick={() => { setEditing(post.id); setTitle(post.title); setContent(post.content_format === "html" ? post.content : plainToHTML(post.content)); setResult(""); window.scrollTo({ top: 0, behavior: "smooth" }); }}>Edit</button><button disabled={busy || aiBusy} onClick={() => remove(post)}>Delete</button></div>}<Comments postId={post.id} token={token} /></article>)}</section></main>;
}
function Comments({ postId, token }: { postId: number; token: string }) {
  const [comments, setComments] = useState<{ id: number; content: string }[]>([]), [content, setContent] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  async function load() { setComments(await request(`/posts/${postId}/comments`)); }
  useEffect(() => { load().catch(e => setError(String(e))); }, [postId]);
  async function send() { setBusy(true); setError(""); try { await request(`/posts/${postId}/comments`, token, { method: "POST", body: JSON.stringify({ content }) }); setContent(""); await load(); } catch (e) { setError(String(e)); } finally { setBusy(false); } }
  return <div><h4>Replies</h4>{error && <p role="alert">{error}</p>}{comments.map(comment => <p key={comment.id} className="reply plain-content">{comment.content}</p>)}{token && <div><label>Write a reply<input maxLength={10000} value={content} onChange={e => setContent(e.target.value)} /></label><button disabled={busy || !content.trim()} onClick={send}>Reply</button></div>}</div>;
}
