const css = `
  .wsl-container {
    position: fixed;
    inset: 0;
    z-index: 50;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--background);
  }

  .wsl-loader-wrapper {
    position: relative;
    width: 120px;
    height: 120px;
  }

  .wsl-juggler {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
  }

  .wsl-head {
    position: absolute;
    top: -34px;
    left: -12px;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: var(--text-secondary);
    transform-origin: center bottom;
    animation: wsl-head-drop 6s infinite;
  }

  .wsl-body {
    position: absolute;
    top: -5px;
    left: -8px;
    width: 16px;
    height: 40px;
    border-radius: 8px;
    background: var(--text-secondary);
  }

  .wsl-arm {
    position: absolute;
    top: -2px;
    width: 8px;
    height: 32px;
    border-radius: 4px;
    background: var(--text-secondary);
    transform-origin: 4px 4px;
  }

  .wsl-right-arm {
    left: 2px;
    animation: wsl-right-arm-juggle 6s infinite;
  }

  .wsl-left-arm {
    left: -10px;
    animation: wsl-left-arm-juggle 6s infinite;
  }

  .wsl-ball {
    position: absolute;
    top: 50%;
    left: 50%;
    width: 14px;
    height: 14px;
    margin-top: -12px;
    margin-left: -7px;
    border-radius: 50%;
  }

 .wsl-ball-1 {
  background: #ff4757; /* Red */
  animation: wsl-ball1 6s infinite;
}

.wsl-ball-2 {
  background: #1e90ff; /* Blue */
  animation: wsl-ball2 6s infinite;
}

.wsl-ball-3 {
  background: #2ed573; /* Green */
  animation: wsl-ball3 6s infinite;
}

  @keyframes wsl-head-drop {
    0%, 50% { transform: rotate(0deg) translate(0, 0); }
    55%, 65% { transform: rotate(8deg) translate(1px, 0); }
    60%, 70% { transform: rotate(-8deg) translate(-1px, 0); }
    75% { transform: rotate(0deg) translate(0, 0); }
    80%, 100% { transform: rotate(-20deg) translate(-2px, 5px); }
  }

  @keyframes wsl-right-arm-juggle {
    0%, 8.33%, 16.66%, 25%, 33.33%, 41.66%, 50% { transform: rotate(-50deg); }
    4.16%, 12.5%, 20.83%, 29.16%, 37.5%, 45.83% { transform: rotate(-10deg); }
    55% { transform: rotate(-70deg); }
    60% { transform: rotate(0deg); }
    68% { transform: rotate(-80deg); }
    75%, 100% { transform: rotate(10deg); }
  }

  @keyframes wsl-left-arm-juggle {
    0%, 8.33%, 16.66%, 25%, 33.33%, 41.66%, 50% { transform: rotate(40deg); }
    4.16%, 12.5%, 20.83%, 29.16%, 37.5%, 45.83% { transform: rotate(10deg); }
    55% { transform: rotate(60deg); }
    62% { transform: rotate(-10deg); }
    70% { transform: rotate(70deg); }
    75%, 100% { transform: rotate(-10deg); }
  }

  @keyframes wsl-ball1 {
    0%, 25%, 50% { transform: translate(25px, 20px); animation-timing-function: ease-out; opacity: 1; }
    8.33%, 33.33% { transform: translate(0px, -45px); animation-timing-function: ease-in; }
    16.66%, 41.66% { transform: translate(-25px, 20px); animation-timing-function: linear; }
    58.33% { transform: translate(15px, -65px); animation-timing-function: ease-in; }
    66.66% { transform: translate(-30px, 30px); animation-timing-function: linear; }
    75% { transform: translate(30px, 15px); animation-timing-function: ease-in; }
    80% { transform: translate(35px, 60px); animation-timing-function: ease-out; }
    85% { transform: translate(40px, 50px); animation-timing-function: ease-in; }
    90% { transform: translate(45px, 60px); opacity: 1; }
    95%, 100% { transform: translate(45px, 60px); opacity: 0; }
  }

  @keyframes wsl-ball2 {
    0%, 25%, 50% { transform: translate(-25px, 20px); animation-timing-function: linear; opacity: 1; }
    8.33%, 33.33% { transform: translate(25px, 20px); animation-timing-function: ease-out; }
    16.66%, 41.66% { transform: translate(0px, -45px); animation-timing-function: ease-in; }
    58.33% { transform: translate(35px, 10px); animation-timing-function: ease-out; }
    66.66% { transform: translate(-10px, -55px); animation-timing-function: ease-in; }
    75% { transform: translate(-35px, 25px); animation-timing-function: linear; }
    83% { transform: translate(-40px, 60px); animation-timing-function: ease-out; }
    88% { transform: translate(-45px, 52px); animation-timing-function: ease-in; }
    93% { transform: translate(-50px, 60px); opacity: 1; }
    98%, 100% { transform: translate(-50px, 60px); opacity: 0; }
  }

  @keyframes wsl-ball3 {
    0%, 25%, 50% { transform: translate(0px, -45px); animation-timing-function: ease-in; opacity: 1; }
    8.33%, 33.33% { transform: translate(-25px, 20px); animation-timing-function: linear; }
    16.66%, 41.66% { transform: translate(25px, 20px); animation-timing-function: ease-out; }
    58.33% { transform: translate(-15px, 35px); animation-timing-function: linear; }
    66.66% { transform: translate(35px, 0px); animation-timing-function: ease-out; }
    75% { transform: translate(5px, -15px); animation-timing-function: ease-in; }
    81% { transform: translate(10px, 60px); animation-timing-function: ease-out; }
    86% { transform: translate(15px, 55px); animation-timing-function: ease-in; }
    91% { transform: translate(20px, 60px); opacity: 1; }
    96%, 100% { transform: translate(20px, 60px); opacity: 0; }
  }

  @media (prefers-reduced-motion: reduce) {
    .wsl-head,
    .wsl-right-arm,
    .wsl-left-arm,
    .wsl-ball {
      animation: none;
    }

    .wsl-ball {
      opacity: 0.8;
    }
  }
`;

export default function WorkSpaceLoader({ label = "Loading" }) {
  return (
    <div
      className="wsl-container"
      role="status"
      aria-live="polite"
      aria-label={label}
    >
      <style>{css}</style>

      <div className="wsl-loader-wrapper" aria-hidden="true">
        <div className="wsl-juggler">
          <div className="wsl-head" />
          <div className="wsl-body" />
          <div className="wsl-arm wsl-right-arm" />
          <div className="wsl-arm wsl-left-arm" />
        </div>

        <div className="wsl-ball wsl-ball-1" />
        <div className="wsl-ball wsl-ball-2" />
        <div className="wsl-ball wsl-ball-3" />
      </div>
    </div>
  );
}
