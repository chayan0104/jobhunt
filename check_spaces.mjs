const spaces = await listTaskSpaces();
console.log("All spaces:", JSON.stringify(spaces.map(s => ({id: s.id, name: s.name, ownership: s.ownership, state: s.state, pages: s.pages?.length})), null, 2));
