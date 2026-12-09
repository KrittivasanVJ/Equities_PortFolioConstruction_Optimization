/** The words of the Architecture page itself: its title, its two views and its code window. */

export const ARCHITECTURE_PAGE = {
  eyebrow: "Architecture",
  title: "How the application works",
  lead: "Two views of the same application. The first shows its components and where each one runs; the second follows every request through the methods it calls, with the code of every call.",
  views: {
    components: { label: "1 · Components", description: "What runs where" },
    requests: { label: "2 · Requests and method calls", description: "Every call, with its code" },
  },
  componentsHint: "Select a component to see what it does and what it talks to.",
  componentsLanes: "See its calls",
  connectedTo: "Connected to",
  requestsHint:
    "One column per layer, one arrow per call, top to bottom in the order they happen. Select a numbered call to open its code: where the call is made, and how it is handled.",
  requestPicker: "Request",
  trigger: "Starts from",
  legend: {
    call: "A method call",
    request: "The HTTP request, browser to server",
    reply: "An answer coming back",
  },
  openCode: "Show the code",
};

export const CALL_WINDOW = {
  modes: { code: "Code", explain: "Explanation" },
  caller: "Where the call is made",
  callee: "How it is handled",
  requestCaller: "Where the request is made · in the browser",
  requestCallee: "How the server handles it",
  theCall: "The call",
  previous: "Previous",
  next: "Next",
  keys: "← → move between calls · Esc closes",
};
