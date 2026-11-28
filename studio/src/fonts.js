import { useEffect, useState } from "react";
import { useDelayRender } from "remotion";
import "@fontsource/montserrat/latin-700.css";
import "@fontsource/montserrat/latin-800.css";
import "@fontsource/montserrat/cyrillic-700.css";
import "@fontsource/montserrat/cyrillic-800.css";
import "@fontsource/montserrat/cyrillic-ext-700.css";
import "@fontsource/montserrat/cyrillic-ext-800.css";

export const useFonts = () => {
  const { delayRender, continueRender } = useDelayRender();
  const [handle] = useState(() => delayRender("fonts"));
  useEffect(() => {
    // fonts.load only fetches the subsets that cover the sample text.
    Promise.all([700, 800].map((w) => document.fonts.load(`${w} 56px Montserrat`, "AaЯяІіЇїЄєҐґ")))
      .then(() => continueRender(handle));
  }, [handle, continueRender]);
};
