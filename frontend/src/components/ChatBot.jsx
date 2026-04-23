import { useState, useRef, useEffect } from "react";
import { getChatResponse } from "../services/api";

export default function ChatBot() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([
    { text: "Hi 👋 Ask me about jobs!", sender: "bot" },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const bottomRef = useRef(null);

  // auto scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const handleSend = async () => {
    if (!input.trim()) return;

    const userText = input;
    setMessages((prev) => [...prev, { text: userText, sender: "user" }]);
    setInput("");
    setLoading(true);

    try {
      const res = await getChatResponse(userText);

      setMessages((prev) => [
        ...prev,
        { text: res.reply, sender: "bot" },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { text: "Server error 😢 Try again later", sender: "bot" },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      {/* Floating Button */}
      <button
        onClick={() => setOpen(!open)}
        className="fixed bottom-5 right-5 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-[#1F6E8C] text-xl text-white shadow-lg transition hover:scale-105"
      >
        💬
      </button>

      {/* Chat Window */}
      {open && (
        <div className="fixed bottom-20 right-5 z-50 w-[340px] rounded-2xl border bg-white shadow-xl">
          
          {/* Header */}
          <div className="flex items-center justify-between rounded-t-2xl bg-[#1F6E8C] px-4 py-3 text-white">
            <h3 className="font-bold">IWS AI Assistant</h3>
            <button onClick={() => setOpen(false)}>✖</button>
          </div>

          {/* Messages */}
          <div className="h-[320px] overflow-y-auto space-y-2 p-3 bg-slate-50">
            {messages.map((msg, i) => (
              <div
                key={i}
                className={`max-w-[80%] whitespace-pre-line rounded-xl px-3 py-2 text-sm ${
                  msg.sender === "user"
                    ? "ml-auto bg-[#1F6E8C] text-white"
                    : "bg-slate-200 text-slate-800"
                }`}
              >
                {msg.text}
              </div>
            ))}

            {loading && (
              <div className="text-sm text-slate-500">Typing...</div>
            )}

            <div ref={bottomRef}></div>
          </div>

          {/* Input */}
          <div className="flex border-t">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about jobs..."
              className="flex-1 px-3 py-2 text-sm outline-none"
              onKeyDown={(e) => e.key === "Enter" && handleSend()}
            />

            <button
              onClick={handleSend}
              className="bg-[#1F6E8C] px-4 text-white font-semibold"
            >
              Send
            </button>
          </div>
        </div>
      )}
    </>
  );
}