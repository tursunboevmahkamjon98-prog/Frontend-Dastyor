import AnnouncementBar from "@/components/landing/AnnouncementBar";
import Header from "@/components/landing/Header";
import Hero from "@/components/landing/Hero";
import FeatureMarquee from "@/components/landing/FeatureMarquee";
import Samples from "@/components/landing/Samples";
import HowItWorks from "@/components/landing/HowItWorks";
import Trust from "@/components/landing/Trust";
import Faq from "@/components/landing/Faq";
import Footer from "@/components/landing/Footer";

export default function LandingPage() {
  return (
    <main className="flex min-h-screen flex-col overflow-x-clip bg-background">
      <AnnouncementBar />
      <Header />
      <Hero />
      <FeatureMarquee />
      <Samples />
      <HowItWorks />
      <Trust />
      <Faq />
      <Footer />
    </main>
  );
}
