import { isScreen } from "./host";

// The same address shows the page around the screens, or one of the two screens inside it.
void (isScreen ? import("./screen") : import("./shell"));
