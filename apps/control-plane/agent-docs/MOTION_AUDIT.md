# Motion review

| Interaction | Duration | Reduced motion | Verification |
| --- | --- | --- | --- |
| Button hover and press | 180 ms | No transition or scaling | CSS inspected |

Full motion interruption testing and spatial frame profiling remain open.

| Before | After | Why | Verdict |
| --- | --- | --- | --- |
| Enter reopened search after a command | Cancel default Enter action and restore focus | Prevent a second activation after ten shortcut toggles | Approve |
| Narrow header hid switch indicators | Scope header rules to direct children | Preserve visible switch state at 320px | Approve |
