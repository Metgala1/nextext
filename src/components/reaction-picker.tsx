"use client";

type ReactionPickerProps = {
  onSelect: (emoji: string) => void;
};

const emojis = ["❤️", "😂", "👍", "🔥", "😮", "👏", "😢", "🙏"];

export default function ReactionPicker({
  onSelect,
}: ReactionPickerProps) {

return (
  <div
    role="group"
    aria-label="Choose a reaction"
    className="flex items-center gap-1 rounded-[14px] border border-border bg-surface p-2"
  >
    {emojis.map((emoji) => (
      <button
        key={emoji}
        type="button"
        aria-label={`React with ${emoji}`}
        onClick={() => onSelect(emoji)}
        className="flex size-9 items-center justify-center rounded-lg text-xl transition-colors duration-[180ms] hover:bg-surface-selected focus-visible:outline-2 focus-visible:outline-accent"
      >
        {emoji}
      </button>
    ))}
  </div>
);

}
