import Search from "@/components/Search";

export default async function Home({ searchParams }: PageProps<"/">) {
  const q = (await searchParams).q;
  const initial = typeof q === "string" ? q : "";
  return (
    <main>
      <h1>MovieGraph</h1>
      <p className="muted lede">Find a movie by describing it, then follow its similar films and the reasons they match.
        10,000 films from Wikipedia and Wikidata.</p>
      <Search initial={initial} />
    </main>
  );
}
