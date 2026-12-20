export async function POST(request) {
  try {
    const body = await request.json().catch(() => null);
    const filename = body?.filename;
    const content = body?.content;

    if (typeof filename !== 'string' || !filename.trim() || typeof content !== 'string') {
      return Response.json({ error: 'Missing filename or content' }, { status: 400 });
    }

    return Response.json(
      {
        success: true,
        filename: filename.trim(),
        storage: 'browser',
      },
      { status: 200 }
    );
  } catch (error) {
    console.error('[api/save] Unexpected error:', error);
    return Response.json({ error: 'Failed to process save request' }, { status: 500 });
  }
}
