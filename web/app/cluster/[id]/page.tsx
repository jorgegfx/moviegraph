export default async function ClusterPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <main><h1>Cluster {id}</h1>{/* TODO: name, description, members by popularity */}</main>;
}
