import { useRef } from 'react';

interface BurgerCompositionProps {
  onAllLoaded?: () => void;
}

/**
 * BurgerComposition
 * Large, centered, 10-layer transparent PNG burger for GSAP ScrollTrigger.
 * Each .burger-layer is an absolute flex-centered wrapper so GSAP x/y/rotation/scale
 * transforms operate cleanly around the exact center of the burger stage.
 */
export default function BurgerComposition({ onAllLoaded }: BurgerCompositionProps) {
  const loadedCount = useRef(0);
  const totalImages = 10;

  function handleImgLoad() {
    loadedCount.current += 1;
    if (loadedCount.current >= totalImages && onAllLoaded) {
      onAllLoaded();
    }
  }

  return (
    <div
      className="burger-composition select-none"
      role="img"
      aria-label="Layered gourmet burger composition"
    >
      {/* Warm light highlight above the burger */}
      <div className="burger-layer highlight-layer" style={{ zIndex: 12 }}>
        <img
          src="/assets/burger/highlight.png"
          alt=""
          aria-hidden="true"
          className="w-[82%] max-w-[520px] h-auto object-contain -translate-y-24"
        />
      </div>

      {/* Soft elliptical shadow beneath the burger */}
      <div className="burger-layer shadow-layer" style={{ zIndex: 0 }}>
        <img
          src="/assets/burger/soft-shadow.png"
          alt=""
          aria-hidden="true"
          className="w-[84%] max-w-[540px] h-auto object-contain translate-y-44"
        />
      </div>

      {/* 10. Bottom bun */}
      <div className="burger-layer bottom-bun" style={{ zIndex: 1 }}>
        <img
          src="/assets/burger/bottom-bun.png"
          alt="Toasted bottom bun"
          onLoad={handleImgLoad}
          className="w-[78%] max-w-[490px] h-auto object-contain"
        />
      </div>

      {/* 9. Second smashed beef patty */}
      <div className="burger-layer patty-two" style={{ zIndex: 2 }}>
        <img
          src="/assets/burger/patty-two.png"
          alt="Second smashed beef patty"
          onLoad={handleImgLoad}
          className="w-[77%] max-w-[485px] h-auto object-contain"
        />
      </div>

      {/* 8. First smashed beef patty */}
      <div className="burger-layer patty-one" style={{ zIndex: 3 }}>
        <img
          src="/assets/burger/patty-one.png"
          alt="First smashed beef patty"
          onLoad={handleImgLoad}
          className="w-[77%] max-w-[485px] h-auto object-contain"
        />
      </div>

      {/* 7. Melted cheddar cheese */}
      <div className="burger-layer cheese" style={{ zIndex: 4 }}>
        <img
          src="/assets/burger/cheese.png"
          alt="Melted cheddar cheese"
          onLoad={handleImgLoad}
          className="w-[82%] max-w-[520px] h-auto object-contain"
        />
      </div>

      {/* 6. Caramelized onions */}
      <div className="burger-layer onions" style={{ zIndex: 5 }}>
        <img
          src="/assets/burger/onions.png"
          alt="Caramelized onions"
          onLoad={handleImgLoad}
          className="w-[68%] max-w-[430px] h-auto object-contain"
        />
      </div>

      {/* 5. House pickles */}
      <div className="burger-layer pickles" style={{ zIndex: 6 }}>
        <img
          src="/assets/burger/pickles.png"
          alt="House pickles"
          onLoad={handleImgLoad}
          className="w-[64%] max-w-[410px] h-auto object-contain"
        />
      </div>

      {/* 4. Ripe tomato */}
      <div className="burger-layer tomato" style={{ zIndex: 7 }}>
        <img
          src="/assets/burger/tomato.png"
          alt="Ripe tomato slice"
          onLoad={handleImgLoad}
          className="w-[72%] max-w-[455px] h-auto object-contain"
        />
      </div>

      {/* 3. Crisp lettuce */}
      <div className="burger-layer lettuce" style={{ zIndex: 8 }}>
        <img
          src="/assets/burger/lettuce.png"
          alt="Crisp lettuce"
          onLoad={handleImgLoad}
          className="w-[80%] max-w-[505px] h-auto object-contain"
        />
      </div>

      {/* 2. Signature sauce */}
      <div className="burger-layer sauce" style={{ zIndex: 9 }}>
        <img
          src="/assets/burger/sauce.png"
          alt="Signature sauce"
          onLoad={handleImgLoad}
          className="w-[66%] max-w-[420px] h-auto object-contain"
        />
      </div>

      {/* 1. Sesame brioche top bun */}
      <div className="burger-layer top-bun" style={{ zIndex: 10 }}>
        <img
          src="/assets/burger/top-bun.png"
          alt="Toasted sesame brioche top bun"
          onLoad={handleImgLoad}
          className="w-[78%] max-w-[495px] h-auto object-contain"
        />
      </div>
    </div>
  );
}
