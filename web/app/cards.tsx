export type Card = { title: string; detail: string; price: string; link: string };

export function Cards({ cards }: { cards: Card[] }) {
  return (
    <ul className="overflow-hidden rounded-2xl border border-line">
      {cards.map((card, index) => (
        <li
          key={index}
          className="step flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-panel px-4 py-3 last:border-b-0"
        >
          <div className="min-w-48 flex-1">
            <p className="line-clamp-2 font-medium wrap-anywhere">{card.title}</p>
            <p className="text-sm text-muted wrap-anywhere">{card.detail}</p>
          </div>
          {card.price && <p className="text-lg font-semibold text-accent-text tabular-nums">{card.price}</p>}
          {card.link.startsWith("https://") && (
            <a
              href={card.link}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`Open ${card.title} in a new tab`}
              className="glass-accent rounded-full px-4 py-1.5 font-medium text-white"
            >
              Open
            </a>
          )}
        </li>
      ))}
    </ul>
  );
}
