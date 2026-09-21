// Motion's animation feature set, loaded in its own chunk after hydration so the first
// paint does not wait for it (see MotionProvider).
import { domAnimation } from "motion/react";

export default domAnimation;
