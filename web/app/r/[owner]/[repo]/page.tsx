import { notFound } from 'next/navigation'
import { Workspace } from '../../../../components/Workspace'
import { repoUrl } from '../../../../lib/labels'
import { options } from '../../../../lib/options'

type Params = { owner: string; repo: string }

export default async function AskPage({ params }: { params: Promise<Params> }) {
  const { owner, repo } = await params
  const url = repoUrl('https://github.com/' + owner + '/' + repo)
  if (!url) notFound()
  return <Workspace key={url} url={url} config={options()} />
}
