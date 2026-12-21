import EventFeed from "@/components/EventFeed";
import ForYou from "@/components/ForYou";
import TravellerCard from "@/components/TravellerCard";
import UserBadge from "@/components/UserBadge";

export default function Home() {
  return (
    <main className="px-4 pt-6 md:px-6 md:pt-10">
      <header className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-muted">Local festivals, temple fairs, markets and events near you</p>
          <h1 className="font-display text-3xl font-bold text-night md:text-4xl">What&apos;s on</h1>
        </div>
        <div className="flex items-center gap-3">
          
          {/* on laptops the badge is in the top bar */}
          <div className="md:hidden"><UserBadge /></div>
        </div>
      </header>
      <TravellerCard />
      <ForYou />
      <EventFeed />
    </main>
  );
}