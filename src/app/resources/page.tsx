"use client";

import Header from "@/components/landing/Header";
import Footer from "@/components/landing/Footer";
import ResourcesLibrary from "@/components/resources/ResourcesLibrary";

export default function ResourcesPage() {
  return (
    <main className="flex min-h-screen flex-col overflow-x-clip bg-background">
      <Header />
      <ResourcesLibrary />
      <Footer />
    </main>
  );
}
