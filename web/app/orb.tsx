export function Orb({ thinking, className }: { thinking: boolean; className: string }) {
  return (
    <span aria-hidden className={`orb shrink-0 ${className}`} data-thinking={thinking}>
      <i />
      <i />
      <i />
    </span>
  );
}
