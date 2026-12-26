import { useCallback, useEffect, useState } from "react";
import {
  Bell,
  Menu,
  ChevronDown,
  UserCircle,
  LogOut,
  Check,
  Circle,
  ExternalLink,
  Trash2,
  Sun,
  Moon,
} from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import GlobalSearch from "../search/GlobalSearch";
import api from "../../services/api";
import { getApiErrorMessage } from "../../services/apiError";
import ProfileAvatar from "../common/ProfileAvatar";

interface TopbarProps {
  onMenuClick: () => void;
}

interface Notification {
  id: number;
  title: string;
  message: string;
  category: string;
  related_entity_type: string | null;
  related_entity_id: number | null;
  status: string;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

interface NotificationListResponse {
  total: number;
  skip: number;
  limit: number;
  notifications: Notification[];
}

const NOTIFICATIONS_PAGE_SIZE = 20;

const pageTitles: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/institutions": "Institutions",
  "/leads": "Leads",
  "/trainers": "Trainers",
  "/assignments": "Assignments",
  "/training-programs": "Training Programs",
  "/collaborations": "Collaborations",
  "/reports": "Reports",
  "/users": "Users",
  "/settings": "Settings",
  "/change-password": "Change Password",
  "/admin/password-reset-requests": "Password Reset Requests",
  "/profile": "My Profile",
};

export default function Topbar({ onMenuClick }: TopbarProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const [isProfileOpen, setIsProfileOpen] = useState(false);
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    const saved = localStorage.getItem("ioft-crm-theme");
    return saved === "dark" ? "dark" : "light";
  });
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [notificationTotal, setNotificationTotal] = useState(0);
  const [isNotificationsLoading, setIsNotificationsLoading] = useState(false);
  const [notificationsError, setNotificationsError] = useState("");
  const [unreadCount, setUnreadCount] = useState<number | null>(null);
  const [unreadCountError, setUnreadCountError] = useState("");
  const [notificationActionId, setNotificationActionId] = useState<
    number | "all" | null
  >(null);

  const currentPage = pageTitles[location.pathname] ?? "IOFT CRM";

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("ioft-crm-theme", theme);
  }, [theme]);

  const refreshUnreadCount = useCallback(async () => {
    try {
      const response = await api.get<{ unread_count: number }>(
        "/notifications/unread-count",
      );
      setUnreadCount(response.data.unread_count);
      setUnreadCountError("");
    } catch (error) {
      setUnreadCount(null);
      setUnreadCountError(
        getApiErrorMessage(error, "Unable to load the unread count."),
      );
    }
  }, []);

  const loadNotifications = useCallback(async (
    skip = 0,
    append = false,
  ) => {
    setIsNotificationsLoading(true);
    setNotificationsError("");
    try {
      const response = await api.get<NotificationListResponse>(
        "/notifications/",
        { params: { skip, limit: NOTIFICATIONS_PAGE_SIZE } },
      );
      setNotifications((previous) =>
        append
          ? [...previous, ...response.data.notifications]
          : response.data.notifications,
      );
      setNotificationTotal(response.data.total);
    } catch (error) {
      setNotificationsError(
        getApiErrorMessage(error, "Unable to load notifications."),
      );
    } finally {
      setIsNotificationsLoading(false);
    }
  }, []);

  useEffect(() => {
    const openNotifications = () => {
      setIsNotificationsOpen(true);
      setIsProfileOpen(false);
      void loadNotifications();
      void refreshUnreadCount();
    };
    window.addEventListener("ioft:open-notifications", openNotifications);
    return () => window.removeEventListener("ioft:open-notifications", openNotifications);
  }, [loadNotifications, refreshUnreadCount]);

  useEffect(() => {
    if (!user) {
      return;
    }

    const initialRefreshId = window.setTimeout(() => {
      void refreshUnreadCount();
    }, 0);
    const intervalId = window.setInterval(() => {
      void refreshUnreadCount();
    }, 60_000);

    return () => {
      window.clearTimeout(initialRefreshId);
      window.clearInterval(intervalId);
    };
  }, [refreshUnreadCount, user]);

  const refreshInbox = async () => {
    await Promise.all([loadNotifications(), refreshUnreadCount()]);
  };

  const updateNotificationReadState = async (
    notification: Notification,
  ) => {
    const action = notification.is_read ? "unread" : "read";
    setNotificationActionId(notification.id);
    try {
      await api.patch(
        `/notifications/${notification.id}/${action}`,
      );
      await refreshInbox();
    } catch (error) {
      setNotificationsError(
        getApiErrorMessage(error, "Unable to update this notification."),
      );
    } finally {
      setNotificationActionId(null);
    }
  };

  const markAllNotificationsRead = async () => {
    setNotificationActionId("all");
    try {
      await api.patch("/notifications/read-all");
      await refreshInbox();
    } catch (error) {
      setNotificationsError(
        getApiErrorMessage(error, "Unable to mark notifications as read."),
      );
    } finally {
      setNotificationActionId(null);
    }
  };

  const clearNotification = async (notificationId: number) => {
    setNotificationActionId(notificationId);
    try {
      await api.delete(`/notifications/${notificationId}`);
      await refreshInbox();
    } catch (error) {
      setNotificationsError(
        getApiErrorMessage(error, "Unable to clear this notification."),
      );
    } finally {
      setNotificationActionId(null);
    }
  };

  const getRelatedRecordPath = (notification: Notification) => {
    const id = notification.related_entity_id;
    if (!id || !Number.isSafeInteger(id) || id < 1) return null;

    const entityType = (notification.related_entity_type ?? "")
      .trim()
      .toUpperCase()
      .replace(/[\s-]+/g, "_");
    const deepLinks: Record<string, string> = {
      LEAD: `/leads?leadId=${id}`,
      FOLLOW_UP: `/leads?followUpId=${id}`,
      INSTITUTION: `/institutions?institutionId=${id}`,
      TRAINER: "/profile",
      TRAINING_PROGRAM: `/training-programs?programId=${id}`,
      TRAINER_ASSIGNMENT: `/assignments?assignmentId=${id}`,
      ASSIGNMENT: `/assignments?assignmentId=${id}`,
      SCHOOL_PARTNERSHIP: `/collaborations?kind=school&recordId=${id}`,
      COLLEGE_ENGAGEMENT: `/collaborations?kind=college&recordId=${id}`,
      BATCH: `/training-programs?batchId=${id}`,
      PASSWORD_RESET_REQUEST: `/admin/password-reset-requests/${id}`,
    };
    return deepLinks[entityType] ?? null;
  };

  const formatTimestamp = (value: string) => {
    const timestamp = new Date(value);
    if (Number.isNaN(timestamp.getTime())) return value;
    return timestamp.toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  };

  const formatCategory = (category: string) =>
    category
      .toLowerCase()
      .replaceAll("_", " ")
      .replace(/\b\w/g, (letter) => letter.toUpperCase());

  const handleLogout = async () => {
    if (isLoggingOut) return;

    setIsLoggingOut(true);
    setIsProfileOpen(false);

    try {
      await logout();
    } finally {
      navigate("/login", { replace: true });
      setIsLoggingOut(false);
    }
  };

  return (
    <header className="sticky top-0 z-30 flex h-[76px] items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6 lg:px-8">
      {/* Left section */}
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          className="rounded-lg p-2 text-slate-600 transition hover:bg-slate-100 lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu size={21} />
        </button>

        <div className="min-w-0">
          <h2 className="truncate text-lg font-semibold text-slate-900">
            {currentPage}
          </h2>

          <nav
            aria-label="Breadcrumb"
            className="hidden items-center gap-2 text-xs text-slate-400 sm:flex"
          >
            <span>IOFT CRM</span>
            <span>/</span>
            <span className="font-medium text-slate-600">
              {currentPage}
            </span>
          </nav>
        </div>
      </div>

      <div className="mx-3 min-w-0 max-w-lg flex-1 sm:mx-6">
        <GlobalSearch />
      </div>

      {/* Right section */}
      <div className="flex shrink-0 items-center gap-1.5 sm:gap-4">
        <button
          type="button"
          onClick={() => setTheme((current) => current === "light" ? "dark" : "light")}
          className="theme-toggle rounded-xl p-2.5 text-slate-600 transition"
          aria-label={`Switch to ${theme === "light" ? "dark" : "daylight"} mode`}
          title={`Switch to ${theme === "light" ? "dark" : "daylight"} mode`}
        >
          {theme === "light" ? <Moon size={19} /> : <Sun size={19} />}
        </button>

        {/* Notifications */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              const willOpen = !isNotificationsOpen;
              setIsNotificationsOpen(willOpen);
              setIsProfileOpen(false);
              if (willOpen) {
                void loadNotifications();
                void refreshUnreadCount();
              }
            }}
            aria-label="Notifications"
            aria-expanded={isNotificationsOpen}
            className="relative rounded-lg p-2.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
          >
            <Bell size={20} />
            {unreadCount !== null && unreadCount > 0 && (
              <span className="absolute -right-0.5 -top-0.5 flex min-h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-semibold leading-none text-white">
                {unreadCount > 99 ? "99+" : unreadCount}
              </span>
            )}
          </button>

          {isNotificationsOpen && (
            <div className="absolute right-0 top-12 z-50 flex max-h-[min(34rem,calc(100vh-6rem))] w-[min(24rem,calc(100vw-2rem))] flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl">
              <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Notifications
                  </h3>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {unreadCount === null
                      ? "Unread count unavailable"
                      : `${unreadCount} unread`}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void markAllNotificationsRead()}
                  disabled={
                    !unreadCount ||
                    notificationActionId !== null ||
                    isNotificationsLoading
                  }
                  className="rounded-md px-2 py-1 text-xs font-medium text-blue-700 transition hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  Mark all read
                </button>
              </div>

              <div className="overflow-y-auto">
                {unreadCountError && !notificationsError && (
                  <p role="alert" className="px-4 pt-3 text-sm text-red-600">
                    {unreadCountError}
                  </p>
                )}

                {notificationsError && (
                  <div className="px-4 py-5 text-center">
                    <p role="alert" className="text-sm text-red-600">
                      {notificationsError}
                    </p>
                    <button
                      type="button"
                      onClick={() => {
                        void loadNotifications();
                        void refreshUnreadCount();
                      }}
                      className="mt-2 rounded-md px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-50"
                    >
                      Try again
                    </button>
                  </div>
                )}

                {isNotificationsLoading && notifications.length === 0 && (
                  <p className="px-4 py-8 text-center text-sm text-slate-500">
                    Loading notifications...
                  </p>
                )}

                {!isNotificationsLoading &&
                  !notificationsError &&
                  notifications.length === 0 && (
                    <p className="px-4 py-8 text-center text-sm text-slate-500">
                      No notifications yet.
                    </p>
                  )}

                {!notificationsError &&
                  notifications.map((notification) => {
                    const relatedPath = getRelatedRecordPath(notification);
                    const actionBusy =
                      notificationActionId === notification.id;

                    return (
                      <article
                        key={notification.id}
                        className={`border-b border-slate-100 px-4 py-3 last:border-b-0 ${
                          notification.is_read ? "bg-white" : "bg-blue-50/60"
                        }`}
                      >
                        <div className="flex items-start gap-2">
                          <div className="min-w-0 flex-1">
                            {relatedPath ? (
                              <button
                                type="button"
                                onClick={() => {
                                  navigate(relatedPath);
                                  setIsNotificationsOpen(false);
                                }}
                                className="flex w-full items-start justify-between gap-2 text-left"
                              >
                                <span className="text-sm font-semibold text-slate-900">
                                  {notification.title}
                                </span>
                                <ExternalLink
                                  size={14}
                                  className="mt-0.5 shrink-0 text-slate-400"
                                />
                              </button>
                            ) : (
                              <p className="text-sm font-semibold text-slate-900">
                                {notification.title}
                              </p>
                            )}
                            <p className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-600">
                              {notification.message}
                            </p>
                            <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1">
                              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                                {formatCategory(notification.category)}
                              </span>
                              <time
                                dateTime={notification.created_at}
                                className="text-xs text-slate-400"
                              >
                                {formatTimestamp(notification.created_at)}
                              </time>
                              {!notification.is_read && (
                                <span className="text-xs font-medium text-blue-700">
                                  Unread
                                </span>
                              )}
                            </div>
                          </div>

                          <div className="flex shrink-0 items-center gap-1">
                            <button
                              type="button"
                              onClick={() =>
                                void updateNotificationReadState(notification)
                              }
                              disabled={
                                actionBusy || notificationActionId === "all"
                              }
                              aria-label={
                                notification.is_read
                                  ? "Mark as unread"
                                  : "Mark as read"
                              }
                              title={
                                notification.is_read
                                  ? "Mark as unread"
                                  : "Mark as read"
                              }
                              className="rounded-md p-1.5 text-slate-400 transition hover:bg-blue-100 hover:text-blue-700 disabled:opacity-50"
                            >
                              {notification.is_read ? (
                                <Circle size={16} />
                              ) : (
                                <Check size={16} />
                              )}
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                void clearNotification(notification.id)
                              }
                              disabled={
                                actionBusy || notificationActionId === "all"
                              }
                              aria-label="Clear notification"
                              title="Clear notification"
                              className="rounded-md p-1.5 text-slate-400 transition hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                            >
                              <Trash2 size={15} />
                            </button>
                          </div>
                        </div>
                      </article>
                    );
                  })}

                {isNotificationsLoading && notifications.length > 0 && (
                  <p className="px-4 py-3 text-center text-xs text-slate-500">
                    Loading...
                  </p>
                )}
              </div>

              {!notificationsError &&
                notifications.length < notificationTotal && (
                  <button
                    type="button"
                    onClick={() =>
                      void loadNotifications(notifications.length, true)
                    }
                    disabled={isNotificationsLoading}
                    className="border-t border-slate-100 px-4 py-3 text-sm font-medium text-blue-700 hover:bg-slate-50 disabled:opacity-50"
                  >
                    Load more
                  </button>
                )}
            </div>
          )}
        </div>

        {/* User profile */}
        <div className="relative border-l border-slate-200 pl-3 sm:pl-4">
          <button
            type="button"
            onClick={() => {
              setIsProfileOpen((previous) => !previous);
              setIsNotificationsOpen(false);
            }}
            aria-label="User profile menu"
            aria-expanded={isProfileOpen}
            className="flex items-center gap-2 rounded-lg p-1.5 transition hover:bg-slate-50"
          >
            <ProfileAvatar
              fullName={user?.full_name ?? "User"}
              photoUrl={user?.photo_url}
              size="sm"
            />

            <div className="hidden text-left sm:block">
              <p className="max-w-32 truncate text-sm font-semibold text-slate-800">
                {user?.full_name ?? "User"}
              </p>

              <p className="text-xs text-slate-500">
                {user?.role?.replaceAll("_", " ") ?? "Account"}
              </p>
            </div>

            <ChevronDown
              size={15}
              className="hidden text-slate-400 sm:block"
            />
          </button>

          {isProfileOpen && (
            <div className="absolute right-0 top-14 z-50 w-52 rounded-xl border border-slate-200 bg-white p-2 shadow-xl">
              <div className="border-b border-slate-100 px-3 py-2">
                <p className="truncate text-sm font-semibold text-slate-800">
                  {user?.full_name ?? "User"}
                </p>

                <p className="truncate text-xs text-slate-500">
                  {user?.email ?? ""}
                </p>
              </div>

              <button
                type="button"
                onClick={() => {
                  setIsProfileOpen(false);
                  navigate("/profile");
                }}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-600 transition hover:bg-slate-50"
              >
                <UserCircle size={17} />
                My Profile
              </button>

              <div className="my-1 border-t border-slate-100" />

              <button
                type="button"
                onClick={handleLogout}
                disabled={isLoggingOut}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-red-600 transition hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <LogOut size={17} />
                {isLoggingOut ? "Logging out..." : "Logout"}
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}