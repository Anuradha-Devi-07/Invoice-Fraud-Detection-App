import "@fontsource-variable/inter";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { AuthProvider, PublicOnly, RequireAdmin, RequireAuth } from "./auth";
import Layout from "./components/Layout";
import Account from "./pages/Account";
import { ToastProvider } from "./components/Toast";
import "./index.css";
import Dashboard from "./pages/Dashboard";
import InvoiceDetail from "./pages/InvoiceDetail";
import Invoices from "./pages/Invoices";
import Login from "./pages/Login";
import NotFound from "./pages/NotFound";
import Register from "./pages/Register";
import ReviewQueue from "./pages/ReviewQueue";
import Upload from "./pages/Upload";
import Users from "./pages/Users";
import { ThemeProvider } from "./theme";

const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <BrowserRouter>
              <Routes>
                <Route element={<PublicOnly />}>
                  <Route path="login" element={<Login />} />
                  <Route path="register" element={<Register />} />
                </Route>
                <Route element={<RequireAuth />}>
                  <Route element={<Layout />}>
                    <Route index element={<Dashboard />} />
                    <Route path="review" element={<ReviewQueue />} />
                    <Route path="invoices" element={<Invoices />} />
                    <Route path="invoices/:id" element={<InvoiceDetail />} />
                    <Route path="upload" element={<Upload />} />
                    <Route path="account" element={<Account />} />
                    <Route element={<RequireAdmin />}>
                      <Route path="users" element={<Users />} />
                    </Route>
                    <Route path="*" element={<NotFound />} />
                  </Route>
                </Route>
              </Routes>
            </BrowserRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  </StrictMode>,
);
