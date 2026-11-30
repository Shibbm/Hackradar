import { Route, Routes } from "react-router-dom";
import { AppShell, RequireAuth } from "./components/Layout";
import Admin from "./pages/admin/Admin";
import { Login, NotFound, Register, SubmitEvent } from "./pages/AuthPages";
import CalendarPage from "./pages/Calendar";
import Explore from "./pages/Explore";
import HackathonDetails from "./pages/HackathonDetails";
import Landing from "./pages/Landing";
import Overview from "./pages/Overview";
import Past from "./pages/Past";
import { Applications, Profile, Saved } from "./pages/UserPages";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/submit" element={<SubmitEvent />} />
      <Route path="/admin/*" element={<RequireAuth admin><Admin /></RequireAuth>} />
      <Route element={<AppShell />}>
        <Route path="/app" element={<Overview />} />
        <Route path="/app/explore/:preset" element={<Explore />} />
        <Route path="/app/past" element={<Past />} />
        <Route path="/app/calendar" element={<CalendarPage />} />
        <Route path="/app/saved" element={<RequireAuth><Saved /></RequireAuth>} />
        <Route path="/app/applications" element={<RequireAuth><Applications /></RequireAuth>} />
        <Route path="/app/profile" element={<RequireAuth><Profile /></RequireAuth>} />
        <Route path="/hackathon/:slug" element={<HackathonDetails />} />
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
