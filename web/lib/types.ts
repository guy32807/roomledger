// Mirrors the answers of api/app/main.py.
export type Me = { name: string; role: "member" | "manager"; org: string; timezone: string };

export type Room = { id: string; name: string; seats: number; opens: string; closes: string };
export type Booking = {
  id: string;
  room_id: string;
  title: string;
  who: string;
  mine: boolean;
  starts: string;
  ends: string;
};
export type Day = { day: string; rooms: Room[]; bookings: Booking[] };

export type Email = { id: number; subject: string; sent_at: string };

export type Usage = { room: string; bookings: number; hours: number; share: number; busiest: string | null };
export type HistoryItem = { id: number; action: string; title: string; who: string; at: string };
export type Found = { id: string; title: string; room: string; who: string; day: string; starts: string };
