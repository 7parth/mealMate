"use client";

import { useEffect, useRef } from "react";

interface Message {
  role: "user" | "assistant";
  content: string;
}

interface Props {
  messages: Message[];
  liveTranscript: string;
  isListening: boolean;
}

export default function Transcript({ messages, liveTranscript, isListening }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, liveTranscript]);

  return (
    <div className="flex flex-col gap-3 overflow-y-auto px-1">
      {messages.map((msg, i) => (
        <div
          key={i}
          className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
        >
          <div
            className={`
              max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap
              ${msg.role === "user"
                ? "bg-indigo-600 text-white rounded-br-sm"
                : "bg-white border border-slate-200 text-slate-800 rounded-bl-sm shadow-sm"
              }
            `}
          >
            {msg.content}
          </div>
        </div>
      ))}

      {/* Live partial transcript */}
      {isListening && liveTranscript && (
        <div className="flex justify-end">
          <div className="max-w-[85%] rounded-2xl rounded-br-sm px-4 py-2.5 text-sm bg-indigo-200 text-indigo-800 italic">
            {liveTranscript}
            <span className="inline-block w-1 h-3.5 ml-1 bg-indigo-500 animate-pulse align-middle" />
          </div>
        </div>
      )}

      <div ref={bottomRef} />
    </div>
  );
}
