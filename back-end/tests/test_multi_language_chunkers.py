"""Tests for multi-language smart chunkers."""

from app.services.chunkers import csharp_chunker, dart_chunker, go_chunker, java_chunker, typescript_chunker


class TestTypeScriptChunker:
    def test_nextjs_route_handler(self) -> None:
        content = '''import { NextResponse } from "next/server";

export async function GET(request: Request) {
  return NextResponse.json({ success: true });
}

export async function POST(request: Request) {
  return NextResponse.json({ success: true });
}
'''
        chunks = typescript_chunker.chunk_file("src/app/api/users/route.ts", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("GET", "nextjs_route_handler") in symbols
        assert ("POST", "nextjs_route_handler") in symbols
        assert any(c.metadata.get("http_method") == "GET" for c in chunks)

    def test_react_component(self) -> None:
        content = '''"use client";

export function RegistrationForm() {
  return <form />;
}

const CandidateFilters = () => {
  return <div />;
};
'''
        chunks = typescript_chunker.chunk_file("src/components/forms/RegistrationForm.tsx", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("RegistrationForm", "react_component") in symbols
        assert ("CandidateFilters", "react_component") in symbols

    def test_typescript_service(self) -> None:
        content = '''export async function createUser(input: CreateUserInput) {
  return prisma.user.create({ data: input });
}

export async function getUsers() {
  return prisma.user.findMany();
}
'''
        chunks = typescript_chunker.chunk_file("src/services/user.service.ts", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("createUser", "async_function") in symbols
        assert ("getUsers", "async_function") in symbols
        assert any(c.metadata.get("layer") == "service" for c in chunks)

    def test_zod_schema(self) -> None:
        content = '''import { z } from "zod";

export const userSchema = z.object({
  email: z.string().email(),
});
'''
        chunks = typescript_chunker.chunk_file("src/schemas/user.schema.ts", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("userSchema", "zod_schema") in symbols

    def test_class_detection(self) -> None:
        content = '''export class UserService {
  async createUser() {}
  async getUsers() {}
}
'''
        chunks = typescript_chunker.chunk_file("src/services/user.service.ts", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("UserService", "class") in symbols or ("UserService", "async_function") in symbols

    def test_language_field(self) -> None:
        content = 'const x = 1;\n'
        chunks = typescript_chunker.chunk_file("file.ts", content)
        if chunks:
            assert chunks[0].language == "typescript"
        chunks_tsx = typescript_chunker.chunk_file("file.tsx", content)
        if chunks_tsx:
            assert chunks_tsx[0].language == "tsx"
        chunks_js = typescript_chunker.chunk_file("file.js", content)
        if chunks_js:
            assert chunks_js[0].language == "javascript"

    def test_imports_detection(self) -> None:
        content = 'import React from "react";\nimport { useState } from "react";\n'
        chunks = typescript_chunker.chunk_file("file.tsx", content)
        types = [c.symbol_type for c in chunks]
        assert "imports" in types


class TestCSharpChunker:
    def test_controller(self) -> None:
        content = '''using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/users")]
public class UsersController : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> GetUsers() {
        return Ok();
    }
}
'''
        chunks = csharp_chunker.chunk_file("Controllers/UsersController.cs", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("UsersController", "controller") in symbols
        assert ("GetUsers", "action_method") in symbols
        assert any(c.metadata.get("http_method") == "GET" for c in chunks)

    def test_minimal_api(self) -> None:
        content = '''app.MapGet("/users", () => Results.Ok());
app.MapPost("/users", () => Results.Ok());
'''
        chunks = csharp_chunker.chunk_file("Program.cs", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert any("GET" in s and "minimal_api_endpoint" in t for s, t in symbols)
        assert any("POST" in s and "minimal_api_endpoint" in t for s, t in symbols)

    def test_language_field(self) -> None:
        chunks = csharp_chunker.chunk_file("Program.cs", 'class Program {}\n')
        if chunks:
            assert chunks[0].language == "csharp"


class TestJavaChunker:
    def test_spring_controller(self) -> None:
        content = '''package com.example;

import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/users")
public class UserController {
    @GetMapping
    public List<User> getUsers() {
        return List.of();
    }
}
'''
        chunks = java_chunker.chunk_file("src/main/java/UserController.java", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("UserController", "spring_controller") in symbols
        assert ("getUsers", "spring_endpoint") in symbols
        assert any(c.metadata.get("http_method") == "GET" for c in chunks)

    def test_language_field(self) -> None:
        chunks = java_chunker.chunk_file("Test.java", 'class Test {}\n')
        if chunks:
            assert chunks[0].language == "java"


class TestDartChunker:
    def test_flutter_widget(self) -> None:
        content = '''import "package:flutter/material.dart";

class HomeScreen extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Container();
  }
}
'''
        chunks = dart_chunker.chunk_file("lib/screens/home_screen.dart", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("HomeScreen", "flutter_widget") in symbols

    def test_top_level_function(self) -> None:
        content = 'void main() => runApp(MaterialApp());\n'
        chunks = dart_chunker.chunk_file("lib/main.dart", content)
        assert any(c.symbol_type == "function" for c in chunks)

    def test_language_field(self) -> None:
        chunks = dart_chunker.chunk_file("main.dart", 'void main() {}\n')
        if chunks:
            assert chunks[0].language == "dart"


class TestGoChunker:
    def test_http_handler(self) -> None:
        content = '''package main

import (
    "net/http"
)

func GetUsersHandler(w http.ResponseWriter, r *http.Request) {}
'''
        chunks = go_chunker.chunk_file("internal/handlers/user_handler.go", content)
        # Regex may match GetUsersHandler after func keyword
        names = [c.symbol_name for c in chunks]
        assert "GetUsersHandler" in names
        # http_handler detection
        assert any(c.symbol_type == "http_handler" for c in chunks)

    def test_struct_and_method(self) -> None:
        content = '''type UserService struct {}

func (s *UserService) CreateUser(ctx context.Context) error {
  return nil
}
'''
        chunks = go_chunker.chunk_file("internal/service.go", content)
        symbols = [(c.symbol_name, c.symbol_type) for c in chunks]
        assert ("UserService", "struct") in symbols
        assert ("CreateUser", "method") in symbols

    def test_test_function(self) -> None:
        content = '''func TestCreateUser(t *testing.T) {}
func TestDeleteUser(t *testing.T) {}
'''
        chunks = go_chunker.chunk_file("handler_test.go", content)
        assert any(c.symbol_type == "test_function" for c in chunks)

    def test_language_field(self) -> None:
        chunks = go_chunker.chunk_file("main.go", 'package main\n')
        if chunks:
            assert chunks[0].language == "go"
