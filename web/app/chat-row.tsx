import { useState } from "react";

export type SavedChat = { id: string; title: string; pinned: boolean };

type Props = {
  chat: SavedChat;
  current: boolean;
  busy: boolean;
  onOpen: () => void;
  onChange: (changes: { title?: string; pinned?: boolean }) => void;
  onDelete: () => void;
};

const action = "flex-1 rounded-xl border border-line px-2 py-1 text-sm hover:bg-panel disabled:opacity-60";

export function ChatRow({ chat, current, busy, onOpen, onChange, onDelete }: Props) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [title, setTitle] = useState<string | null>(null);

  function save() {
    const changed = title?.trim();
    setTitle(null);
    if (changed && changed !== chat.title) onChange({ title: changed });
  }

  return (
    <li
      onKeyDown={(event) => event.key === "Escape" && setMenuOpen(false)}
      className={`step rounded-2xl transition-colors ${current ? "bg-panel font-medium" : "hover:bg-panel"}`}
    >
      <div className="flex items-center">
        {title === null ? (
          <button
            onClick={onOpen}
            disabled={busy}
            aria-current={current}
            title={chat.title}
            className="flex min-w-0 flex-1 items-center gap-2 px-3 py-2 text-left"
          >
            {chat.pinned && (
              <svg viewBox="0 0 16 16" className="size-3.5 shrink-0 text-accent-text" fill="currentColor" role="img" aria-label="Pinned">
                <path d="M5 1h6v1.5l-1 .8v3.6l2.2 2.3V11H8.7v4L8 16l-.7-1v-4H3.8V9.2L6 6.9V3.3l-1-.8z" />
              </svg>
            )}
            <span className="truncate">{chat.title}</span>
          </button>
        ) : (
          <input
            autoFocus
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            onFocus={(event) => event.target.select()}
            onBlur={save}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.nativeEvent.isComposing) save();
              if (event.key === "Escape") setTitle(null);
            }}
            maxLength={100}
            aria-label="Chat name"
            className="m-1 min-w-0 flex-1 rounded-xl border border-line bg-panel px-2 py-1 font-normal"
          />
        )}
        <button
          onClick={() => setMenuOpen((open) => !open)}
          aria-expanded={menuOpen}
          aria-label={`Options for ${chat.title}`}
          className="rounded-xl px-3 py-2 text-muted hover:text-foreground"
        >
          ⋯
        </button>
      </div>
      {menuOpen && (
        <div className="flex gap-1.5 px-2 pb-2 font-normal">
          <button
            onClick={() => {
              setMenuOpen(false);
              setTitle(chat.title);
            }}
            disabled={busy}
            className={action}
          >
            Rename
          </button>
          <button
            onClick={() => {
              setMenuOpen(false);
              onChange({ pinned: !chat.pinned });
            }}
            disabled={busy}
            className={action}
          >
            {chat.pinned ? "Unpin" : "Pin"}
          </button>
          <button onClick={onDelete} disabled={busy} className={`${action} text-danger`}>
            Delete
          </button>
        </div>
      )}
    </li>
  );
}
