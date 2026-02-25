import type { FormEvent } from "react";
import { SendHorizontal } from "lucide-react";

type ChatMessage = { role: "agent" | "customer"; text: string };

type Props = {
  open: boolean;
  messages: ChatMessage[];
  onSend: (msg: ChatMessage) => void;
};

export function ChatPanel({ open, messages, onSend }: Props) {
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const formData = new FormData(form);
    const role = (formData.get("role") as "agent" | "customer") ?? "agent";
    const text = String(formData.get("text") ?? "").trim();
    if (!text) return;
    onSend({ role, text });
    form.reset();
  };

  return (
    <section className={open ? "chat-drawer open glass" : "chat-drawer glass"}>
      <h3>Omnichannel Chat</h3>
      <div className="chat-list">
        {messages.slice(-18).map((message, i) => (
          <div key={`${message.role}-${i}`} className={`chat-msg ${message.role}`}>
            <b>{message.role}</b>
            <p>{message.text}</p>
          </div>
        ))}
      </div>
      <form className="chat-input" onSubmit={submit}>
        <select name="role" defaultValue="agent">
          <option value="agent">Agent</option>
          <option value="customer">Customer</option>
        </select>
        <input name="text" placeholder="Type message" />
        <button className="icon-btn" type="submit"><SendHorizontal size={16} /></button>
      </form>
    </section>
  );
}
