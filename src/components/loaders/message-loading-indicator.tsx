
const css = `
  .nextext-message-loader {
    display: flex;
    width: 100%;
    height: 100%;
    align-items: center;
    justify-content: center;
    gap: 10px;
  }

  .nextext-message-loader .ball {
    width: 10px;
    height: 10px;
    flex-shrink: 0;
    border-radius: 50%;
    animation: nextext-bounce 1s alternate infinite;
  }

  .nextext-message-loader .ball:nth-child(1) {
   background: #ffffff;
  }

  .nextext-message-loader .ball:nth-child(2) {
    background: #1e90ff;
    animation-delay: 0.25s;
  }

  .nextext-message-loader .ball:nth-child(3) {
    background: #ffffff;
    animation-delay: 0.5s;
  }

  @keyframes nextext-bounce {
    from {
      transform: scale(2);
    }
    to {
      transform: scale(1);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .nextext-message-loader .ball {
      animation: none;
    }
  }
`;

export default function MessageLoadingIndicator() {
  return (
    <div
      className="flex h-[84px] w-full items-center justify-center"
      role="status"
      aria-label="Loading messages"
    >
      <style>{css}</style>

      <div className="nextext-message-loader" aria-hidden="true">
        <div className="ball" />
        <div className="ball" />
        <div className="ball" />
      </div>
    </div>
  );
}
