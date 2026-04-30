import { useState, useRef, useEffect } from "react";
import { getChatResponse } from "../services/api";

export default function ChatBot() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([
    {
      text: "Hi 👋 I’m your IWS assistant. Ask me about posting tasks, applying for jobs, dashboards, and profiles.",
      sender: "bot",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const getFriendlyErrorMessage = (error) => {
    const message = String(error?.message || "").toLowerCase();

    if (
      message.includes("ollama") ||
      message.includes("connection") ||
      message.includes("failed to fetch") ||
      message.includes("500")
    ) {
      return "Ollama is not running. Please open CMD and run: ollama serve";
    }

    if (message.includes("timeout")) {
      return "Ollama took too long to reply. Please try again.";
    }

    if (message.includes("session expired")) {
      return "Your session expired. Please login again.";
    }

    if (message.includes("not authenticated")) {
      return "Please login first to use the assistant.";
    }

    if (message.includes("invalid token")) {
      return "Your login session is invalid. Please login again.";
    }

    return error?.message || "Server error 😢 Please try again.";
  };

  const addBotMessage = (text) => {
    setMessages((prev) => [
      ...prev,
      {
        text,
        sender: "bot",
      },
    ]);
  };

  const handleSend = async () => {
    if (!input.trim() || loading) return;

    const userText = input.trim();

    setMessages((prev) => [...prev, { text: userText, sender: "user" }]);
    setInput("");
    setLoading(true);

    try {
      const res = await getChatResponse(userText);

      addBotMessage(
        res?.reply ||
          "I’m here to help with jobs, tasks, applications, and account support."
      );
    } catch (error) {
      console.error("Chat error:", error);
      addBotMessage(getFriendlyErrorMessage(error));
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="fixed bottom-5 right-5 z-50 flex h-14 w-14 items-center justify-center rounded-full bg-[#1F6E8C] text-xl text-white shadow-lg transition hover:scale-105"
      >
        💬
      </button>

      {open && (
        <div className="fixed bottom-20 right-5 z-50 w-[340px] overflow-hidden rounded-2xl border bg-white shadow-xl">
          <div className="flex items-center justify-between bg-[#1F6E8C] px-4 py-3 text-white">
            <h3 className="font-bold">IWS AI Assistant</h3>

            <button
              type="button"
              onClick={() => setOpen(false)}
              className="text-lg font-bold text-white"
            >
              ✖
            </button>
          </div>

          <div className="h-[320px] space-y-2 overflow-y-auto bg-slate-50 p-3">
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
              <div className="max-w-[80%] rounded-xl bg-slate-200 px-3 py-2 text-sm text-slate-600">
                Typing...
              </div>
            )}

            <div ref={bottomRef} />
          </div>

          <div className="flex border-t">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about jobs..."
              className="flex-1 px-3 py-2 text-sm outline-none"
              onKeyDown={(e) => {
                if (e.key === "Enter" && !loading) {
                  handleSend();
                }
              }}
            />

            <button
              type="button"
              onClick={handleSend}
              disabled={loading || !input.trim()}
              className="bg-[#1F6E8C] px-4 font-semibold text-white disabled:opacity-70"
            >
              Send
            </button>
          </div>
        </div>
      )}
    </>
  );
}