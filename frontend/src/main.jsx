import { QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { errorText, notify } from "./api";
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider, ToastProvider } from "./auth";
import "@fontsource-variable/figtree";
import "./styles/app.css";
import { enableColumnResize } from "./columnResize";
import { enableTableSort } from "./tableSort";

// A page whose data cannot be loaded says so (once per failure), instead of staying blank. Background polling is silent.
const qc = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
  queryCache: new QueryCache({
    onError: (e, q) => {
      if (e?.response?.status === 401 || e?.config?.silent || q.meta?.silent || q.state.data !== undefined) return;
      if (e?.response?.data?.code === "password_change_required") return;   // first sign-in: My profile already asks for the new password
      notify({ tone: "bad", title: "Could not load this information", text: errorText(e) });
    },
  }),
});

enableColumnResize();   // every table: drag a column edge to widen / narrow it (double-click to reset)
enableTableSort();      // every list table: click a column heading to sort by it

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <QueryClientProvider client={qc}>
      <BrowserRouter>
        <ToastProvider>
          <AuthProvider><App /></AuthProvider>
        </ToastProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>
);
