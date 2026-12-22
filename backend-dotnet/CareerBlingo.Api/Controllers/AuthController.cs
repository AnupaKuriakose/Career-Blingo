using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.IdentityModel.Tokens;

namespace CareerBlingo.Api.Controllers;

public record LoginRequestDto(string Username, string Password);

[ApiController]
[Route("api/[controller]")]
public class AuthController(IConfiguration config) : ControllerBase
{
    private static readonly Dictionary<string, (string Password, string Role, string DisplayName)> DemoUsers = new()
    {
        ["alex_rivera"] = ("blingo123", "candidate", "Alex Rivera"),
        ["senior_swe"] = ("blingo123", "candidate", "Senior SWE"),
    };

    [HttpPost("login")]
    public IActionResult Login([FromBody] LoginRequestDto req)
    {
        var username = req.Username.Trim();
        if (!DemoUsers.TryGetValue(username, out var user) || user.Password != req.Password)
            return Unauthorized(new { detail = "Invalid username or password." });

        var secret = config["JWT_SECRET"] ?? "career-blingo-dev-jwt-secret-change-in-prod-32chars";
        var key = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(secret));
        var creds = new SigningCredentials(key, SecurityAlgorithms.HmacSha256);

        var claims = new[]
        {
            new Claim(JwtRegisteredClaimNames.Sub, username),
            new Claim(ClaimTypes.Role, user.Role),
            new Claim("name", user.DisplayName),
        };

        var token = new JwtSecurityToken(
            claims: claims,
            expires: DateTime.UtcNow.AddHours(24),
            signingCredentials: creds);

        return Ok(new
        {
            access_token = new JwtSecurityTokenHandler().WriteToken(token),
            token_type = "bearer",
            user = new { username, role = user.Role, display_name = user.DisplayName }
        });
    }

    [Authorize]
    [HttpGet("me")]
    public IActionResult Me()
    {
        var sub = User.FindFirstValue(JwtRegisteredClaimNames.Sub) ?? User.FindFirstValue(ClaimTypes.NameIdentifier) ?? "";
        var role = User.FindFirstValue(ClaimTypes.Role) ?? "candidate";
        var name = User.FindFirstValue("name") ?? sub;
        return Ok(new { username = sub, role, display_name = name });
    }
}
