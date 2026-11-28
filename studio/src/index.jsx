import { Composition, registerRoot } from "remotion";
import { Chat } from "./Chat";
import { Cinema } from "./Cinema";
import { Story } from "./Story";

const FPS = 30;
const empty = { title: "", ending: "", lines: [], labels: { you: "", ai: "" }, endingStart: 1, duration: 2 };

const story = { series: "", hook: "", credit: "", ending: [], scenes: [], endingStart: 1, duration: 2 };

const Root = () => (
  <>
  <Composition
    id="Chat"
    component={Chat}
    width={1080}
    height={1920}
    fps={FPS}
    durationInFrames={FPS * 2}
    defaultProps={empty}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.ceil(props.duration * FPS) })}
  />
  <Composition
    id="Story"
    component={Story}
    width={1080}
    height={1920}
    fps={FPS}
    durationInFrames={FPS * 2}
    defaultProps={story}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.ceil(props.duration * FPS) })}
  />
  <Composition
    id="Cinema"
    component={Cinema}
    width={1080}
    height={1920}
    fps={FPS}
    durationInFrames={FPS * 2}
    defaultProps={{ shots: [], scenes: [], endingStart: 1, duration: 2 }}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.ceil(props.duration * FPS) })}
  />
  </>
);

registerRoot(Root);
