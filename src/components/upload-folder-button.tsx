
"use client";

type UploadFolderButtonProps = {
  onClick: () => void;
  disabled?: boolean;
};

export default function UploadFolderButton({
  onClick,
  disabled = false,
}: UploadFolderButtonProps) {
  return (
    <button
      type="button"
      aria-label="Attach files"
      title="Attach files"
      onClick={onClick}
      disabled={disabled}
      className="group flex size-11 shrink-0 items-center justify-center rounded-full border border-border/70 bg-transparent transition-colors duration-200 hover:bg-surface-selected disabled:cursor-not-allowed disabled:opacity-50"
    >
      <span
        className="relative block h-[26px] w-[32px] animate-[folder-float_2.5s_ease-in-out_infinite] transition-transform duration-300 group-hover:-translate-y-0.5"
        aria-hidden="true"
      >
        {/* Back of folder */}
        <span className="absolute inset-x-0 bottom-0 top-[3px] rounded-[4px] bg-[#ff9a56]" />

        {/* Folder tab */}
        <span className="absolute left-[2px] top-px h-[5px] w-4 rounded-t-[3px] bg-[#8bc9df]" />

        {/* Folder front */}
        <span className="absolute inset-x-0 bottom-0 top-[7px] origin-bottom rounded-[4px] bg-[#ffd166] transition-transform duration-300 group-hover:[transform:perspective(40px)_rotateX(-20deg)_skewX(5deg)]" />
      </span>

      <style jsx>{`
        @keyframes folder-float {
          0%, 100% {
            transform: translateY(0);
          }
          50% {
            transform: translateY(-3px);
          }
        }

        @media (prefers-reduced-motion: reduce) {
          span {
            animation: none !important;
          }
        }
      `}</style>
    </button>
  );
}

