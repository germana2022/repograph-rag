from app.services.chunkers import csharp_chunker

content = """using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/users")]
public class UsersController : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> GetUsers() {
        return Ok();
    }

    [HttpPost]
    public async Task<IActionResult> CreateUser() {
        return Ok();
    }

    [HttpDelete]
    public async Task<IActionResult> DeleteUser(int id) {
        return Ok();
    }
}
"""
chunks = csharp_chunker.chunk_file('Controllers/UsersController.cs', content)
print('All chunks:')
for c in chunks:
    print(f'  {c.symbol_name} | {c.symbol_type} | http={c.metadata.get("http_method","?")} | lines={c.start_line}-{c.end_line}')
