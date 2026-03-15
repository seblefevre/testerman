"""
TTCN3 Core Logic - Essential TTCN3 Functionality

This module provides the fundamental building blocks for TTCN3 test execution:
- Lexer: Tokenizes TTCN3 source code
- Parser: Builds abstract syntax trees from tokens
- Type System: TTCN3 type definitions
- Expression Evaluator: Executes TTCN3 expressions
- Verdict Engine: Test verdict generation and tracking

Scope (Phase 4):
- Basic type system (int, bool, string, record)
- Expression evaluation and operators
- Function calls and definitions
- Verdict generation
- Variable scoping and context

Not implemented (future phases):
- Module system
- Advanced types (unions, enumerations)
- Template matching
- Timers
- Port communication
"""

from typing import List, Dict, Any, Optional, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import re
import json


# ============================================================================
# Token System
# ============================================================================

class TokenType(Enum):
    """TTCN3 token types"""
    # Keywords
    MODULE = "module"
    IMPORT = "import"
    CONST = "const"
    VAR = "var"
    FUNCTION = "function"
    TEST = "test"
    RECORD = "record"
    RETURNS = "returns"
    SETVERDICT = "setverdict"
    
    # Literals
    INT = "int"
    BOOL = "bool"
    STRING = "string"
    TRUE = "true"
    FALSE = "false"
    
    # Verdicts
    PASS = "pass"
    FAIL = "fail"
    INCONC = "inconc"
    ERROR = "error"
    
    # Operators
    ASSIGN = ":="
    PLUS = "+"
    MINUS = "-"
    MULT = "*"
    DIV = "/"
    MOD = "mod"
    EQ = "=="
    NEQ = "!="
    LT = "<"
    GT = ">"
    LTE = "<="
    GTE = ">="
    AND = "and"
    OR = "or"
    NOT = "not"
    
    # Delimiters
    LBRACE = "{"
    RBRACE = "}"
    LPAREN = "("
    RPAREN = ")"
    LBRACKET = "["
    RBRACKET = "]"
    SEMICOLON = ";"
    COMMA = ","
    DOT = "."
    COLON = ":"
    
    # Control
    IF = "if"
    ELSE = "else"
    FOR = "for"
    TO = "to"
    WHILE = "while"
    BREAK = "break"
    CONTINUE = "continue"
    
    # Special
    IDENTIFIER = "identifier"
    NUMBER = "number"
    STRING_LITERAL = "string_literal"
    EOF = "eof"


@dataclass
class Token:
    """Represents a token in TTCN3 source"""
    type: TokenType
    value: Any
    line: int
    column: int


# ============================================================================
# Type System
# ============================================================================

class TTCNType(ABC):
    """Base class for TTCN3 types"""
    
    @abstractmethod
    def type_name(self) -> str:
        """Return name of this type"""
        pass
    
    @abstractmethod
    def is_compatible(self, other: 'TTCNType') -> bool:
        """Check if this type is compatible with another"""
        pass
    
    @abstractmethod
    def default_value(self) -> Any:
        """Return default value for this type"""
        pass


class IntType(TTCNType):
    """Integer type"""
    
    def type_name(self) -> str:
        return "int"
    
    def is_compatible(self, other: TTCNType) -> bool:
        return isinstance(other, IntType)
    
    def default_value(self) -> Any:
        return 0


class BoolType(TTCNType):
    """Boolean type"""
    
    def type_name(self) -> str:
        return "bool"
    
    def is_compatible(self, other: TTCNType) -> bool:
        return isinstance(other, BoolType)
    
    def default_value(self) -> Any:
        return False


class StringType(TTCNType):
    """String type"""
    
    def type_name(self) -> str:
        return "string"
    
    def is_compatible(self, other: TTCNType) -> bool:
        return isinstance(other, StringType)
    
    def default_value(self) -> Any:
        return ""


class RecordType(TTCNType):
    """Record (structured) type"""
    
    def __init__(self, name: str, fields: Dict[str, TTCNType]):
        self.name = name
        self.fields = fields
    
    def type_name(self) -> str:
        return self.name
    
    def is_compatible(self, other: TTCNType) -> bool:
        if not isinstance(other, RecordType):
            return False
        return self.name == other.name
    
    def default_value(self) -> Any:
        return {field: field_type.default_value() 
                for field, field_type in self.fields.items()}


class VoidType(TTCNType):
    """Void type (no return value)"""
    
    def type_name(self) -> str:
        return "void"
    
    def is_compatible(self, other: TTCNType) -> bool:
        return isinstance(other, VoidType)
    
    def default_value(self) -> Any:
        return None


# ============================================================================
# Verdict System
# ============================================================================

class VerdictValue(Enum):
    """TTCN3 verdict values"""
    PASS = "pass"
    FAIL = "fail"
    INCONC = "inconc"
    ERROR = "error"


@dataclass
class Verdict:
    """Test verdict with optional reason"""
    value: VerdictValue
    reason: Optional[str] = None
    timestamp: float = field(default_factory=lambda: __import__('time').time())
    
    def __str__(self) -> str:
        if self.reason:
            return f"{self.value.value}: {self.reason}"
        return self.value.value


# ============================================================================
# AST Nodes
# ============================================================================

class ASTNode(ABC):
    """Base class for AST nodes"""
    
    @abstractmethod
    def accept(self, visitor: 'ASTVisitor') -> Any:
        """Accept visitor for traversal"""
        pass


@dataclass
class Program(ASTNode):
    """Root AST node - entire program"""
    module_name: str
    imports: List[str]
    test_cases: List['TestCaseDef']
    functions: List['FunctionDef']
    types: Dict[str, TTCNType]
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_program(self)


@dataclass
class TestCaseDef(ASTNode):
    """Test case definition"""
    name: str
    parameters: List['Parameter']
    body: 'Block'
    expected_verdict: Optional[VerdictValue] = None
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_test_case(self)


@dataclass
class FunctionDef(ASTNode):
    """Function definition"""
    name: str
    parameters: List['Parameter']
    return_type: TTCNType
    body: 'Block'
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_function_def(self)


@dataclass
class Parameter:
    """Function/test parameter"""
    name: str
    param_type: TTCNType
    default_value: Optional[Any] = None


@dataclass
class Block(ASTNode):
    """Code block (sequence of statements)"""
    statements: List['Statement']
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_block(self)


@dataclass
class Statement(ASTNode):
    """Base statement"""
    pass


@dataclass
class VarDeclaration(Statement):
    """Variable declaration: var int x := 5;"""
    name: str
    var_type: TTCNType
    initial_value: Optional['Expression'] = None
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_var_declaration(self)


@dataclass
class Assignment(Statement):
    """Assignment: x := y + 1;"""
    target: str
    value: 'Expression'
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_assignment(self)


@dataclass
class SetVerdictStatement(Statement):
    """Set verdict: setverdict(pass);"""
    verdict: 'Expression'
    reason: Optional['Expression'] = None
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_setverdict(self)


@dataclass
class IfStatement(Statement):
    """If statement: if (condition) { ... } else { ... }"""
    condition: 'Expression'
    then_block: Block
    else_block: Optional[Block] = None
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_if_statement(self)


@dataclass
class ForStatement(Statement):
    """For loop: for i := 1 to 10 { ... }"""
    var_name: str
    start: 'Expression'
    end: 'Expression'
    body: Block
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_for_statement(self)


@dataclass
class WhileStatement(Statement):
    """While loop: while (condition) { ... }"""
    condition: 'Expression'
    body: Block
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_while_statement(self)


@dataclass
class FunctionCallStatement(Statement):
    """Function call as statement: foo(1, 2);"""
    call: 'FunctionCall'
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_function_call_statement(self)


@dataclass
class BreakStatement(Statement):
    """Break statement"""
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_break(self)


@dataclass
class ContinueStatement(Statement):
    """Continue statement"""
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_continue(self)


@dataclass
class Expression(ASTNode):
    """Base expression"""
    pass


@dataclass
class Literal(Expression):
    """Literal value: 42, true, "hello" """
    value: Any
    literal_type: TTCNType
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_literal(self)


@dataclass
class Variable(Expression):
    """Variable reference: x"""
    name: str
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_variable(self)


@dataclass
class BinaryOp(Expression):
    """Binary operation: x + y, a == b, etc."""
    left: Expression
    operator: str
    right: Expression
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_binary_op(self)


@dataclass
class UnaryOp(Expression):
    """Unary operation: not x, -x"""
    operator: str
    operand: Expression
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_unary_op(self)


@dataclass
class FunctionCall(Expression):
    """Function call: foo(1, 2, 3)"""
    name: str
    arguments: List[Expression]
    
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_function_call(self)


# ============================================================================
# Lexer
# ============================================================================

class TTCN3Lexer:
    """Tokenizes TTCN3 source code"""
    
    KEYWORDS = {
        'module', 'import', 'const', 'var', 'function', 'test',
        'record', 'returns', 'setverdict',
        'int', 'bool', 'string',
        'true', 'false',
        'pass', 'fail', 'inconc', 'error',
        'if', 'else', 'for', 'to', 'while', 'break', 'continue',
        'and', 'or', 'not', 'mod'
    }
    
    OPERATORS = {
        ':=': TokenType.ASSIGN,
        '+': TokenType.PLUS,
        '-': TokenType.MINUS,
        '*': TokenType.MULT,
        '/': TokenType.DIV,
        '==': TokenType.EQ,
        '!=': TokenType.NEQ,
        '<': TokenType.LT,
        '>': TokenType.GT,
        '<=': TokenType.LTE,
        '>=': TokenType.GTE,
    }
    
    def __init__(self, source: str):
        self.source = source
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens: List[Token] = []
    
    def tokenize(self) -> List[Token]:
        """Tokenize entire source"""
        while self.pos < len(self.source):
            self._skip_whitespace_and_comments()
            
            if self.pos >= len(self.source):
                break
            
            ch = self.source[self.pos]
            
            # String literal
            if ch == '"':
                self._tokenize_string()
            # Number
            elif ch.isdigit():
                self._tokenize_number()
            # Identifier or keyword
            elif ch.isalpha() or ch == '_':
                self._tokenize_identifier()
            # Operators and delimiters
            elif ch == '{':
                self._add_token(TokenType.LBRACE, '{')
                self._advance()
            elif ch == '}':
                self._add_token(TokenType.RBRACE, '}')
                self._advance()
            elif ch == '(':
                self._add_token(TokenType.LPAREN, '(')
                self._advance()
            elif ch == ')':
                self._add_token(TokenType.RPAREN, ')')
                self._advance()
            elif ch == '[':
                self._add_token(TokenType.LBRACKET, '[')
                self._advance()
            elif ch == ']':
                self._add_token(TokenType.RBRACKET, ']')
                self._advance()
            elif ch == ';':
                self._add_token(TokenType.SEMICOLON, ';')
                self._advance()
            elif ch == ',':
                self._add_token(TokenType.COMMA, ',')
                self._advance()
            elif ch == '.':
                self._add_token(TokenType.DOT, '.')
                self._advance()
            elif ch == ':':
                if self._peek() == '=':
                    self._add_token(TokenType.ASSIGN, ':=')
                    self._advance()
                    self._advance()
                else:
                    self._add_token(TokenType.COLON, ':')
                    self._advance()
            elif ch == '+':
                self._add_token(TokenType.PLUS, '+')
                self._advance()
            elif ch == '-':
                self._add_token(TokenType.MINUS, '-')
                self._advance()
            elif ch == '*':
                self._add_token(TokenType.MULT, '*')
                self._advance()
            elif ch == '/':
                self._add_token(TokenType.DIV, '/')
                self._advance()
            elif ch == '=':
                if self._peek() == '=':
                    self._add_token(TokenType.EQ, '==')
                    self._advance()
                    self._advance()
                else:
                    raise SyntaxError(f"Unexpected character '=' at line {self.line}")
            elif ch == '!':
                if self._peek() == '=':
                    self._add_token(TokenType.NEQ, '!=')
                    self._advance()
                    self._advance()
                else:
                    raise SyntaxError(f"Unexpected character '!' at line {self.line}")
            elif ch == '<':
                if self._peek() == '=':
                    self._add_token(TokenType.LTE, '<=')
                    self._advance()
                    self._advance()
                else:
                    self._add_token(TokenType.LT, '<')
                    self._advance()
            elif ch == '>':
                if self._peek() == '=':
                    self._add_token(TokenType.GTE, '>=')
                    self._advance()
                    self._advance()
                else:
                    self._add_token(TokenType.GT, '>')
                    self._advance()
            else:
                raise SyntaxError(f"Unexpected character '{ch}' at line {self.line}, column {self.column}")
        
        self._add_token(TokenType.EOF, None)
        return self.tokens
    
    def _tokenize_string(self):
        """Tokenize string literal"""
        quote = self.source[self.pos]
        self._advance()  # Skip opening quote
        start = self.pos
        
        while self.pos < len(self.source) and self.source[self.pos] != quote:
            self._advance()
        
        if self.pos >= len(self.source):
            raise SyntaxError(f"Unterminated string at line {self.line}")
        
        value = self.source[start:self.pos]
        self._add_token(TokenType.STRING_LITERAL, value)
        self._advance()  # Skip closing quote
    
    def _tokenize_number(self):
        """Tokenize number"""
        start = self.pos
        
        while self.pos < len(self.source) and self.source[self.pos].isdigit():
            self._advance()
        
        value = int(self.source[start:self.pos])
        self._add_token(TokenType.NUMBER, value)
    
    def _tokenize_identifier(self):
        """Tokenize identifier or keyword"""
        start = self.pos
        
        while self.pos < len(self.source) and (self.source[self.pos].isalnum() or self.source[self.pos] == '_'):
            self._advance()
        
        value = self.source[start:self.pos]
        
        # Check if keyword
        if value in self.KEYWORDS:
            token_type = TokenType[value.upper()]
            self._add_token(token_type, value)
        else:
            self._add_token(TokenType.IDENTIFIER, value)
    
    def _skip_whitespace_and_comments(self):
        """Skip whitespace and comments"""
        while self.pos < len(self.source):
            ch = self.source[self.pos]
            
            if ch.isspace():
                if ch == '\n':
                    self.line += 1
                    self.column = 1
                else:
                    self.column += 1
                self.pos += 1
            elif ch == '/' and self._peek() == '/':
                # Line comment
                while self.pos < len(self.source) and self.source[self.pos] != '\n':
                    self.pos += 1
            elif ch == '/' and self._peek() == '*':
                # Block comment
                self.pos += 2
                while self.pos < len(self.source) - 1:
                    if self.source[self.pos] == '*' and self.source[self.pos + 1] == '/':
                        self.pos += 2
                        break
                    if self.source[self.pos] == '\n':
                        self.line += 1
                        self.column = 1
                    else:
                        self.column += 1
                    self.pos += 1
            else:
                break
    
    def _advance(self):
        """Move to next character"""
        if self.pos < len(self.source):
            if self.source[self.pos] == '\n':
                self.line += 1
                self.column = 1
            else:
                self.column += 1
            self.pos += 1
    
    def _peek(self, offset: int = 1) -> Optional[str]:
        """Peek ahead"""
        pos = self.pos + offset
        if pos < len(self.source):
            return self.source[pos]
        return None
    
    def _add_token(self, token_type: TokenType, value: Any):
        """Add token to list"""
        self.tokens.append(Token(token_type, value, self.line, self.column))


# ============================================================================
# Visitor Pattern for AST
# ============================================================================

class ASTVisitor(ABC):
    """Visitor for traversing AST"""
    
    @abstractmethod
    def visit_program(self, node: Program) -> Any: pass
    
    @abstractmethod
    def visit_test_case(self, node: TestCaseDef) -> Any: pass
    
    @abstractmethod
    def visit_function_def(self, node: FunctionDef) -> Any: pass
    
    @abstractmethod
    def visit_block(self, node: Block) -> Any: pass
    
    @abstractmethod
    def visit_var_declaration(self, node: VarDeclaration) -> Any: pass
    
    @abstractmethod
    def visit_assignment(self, node: Assignment) -> Any: pass
    
    @abstractmethod
    def visit_setverdict(self, node: SetVerdictStatement) -> Any: pass
    
    @abstractmethod
    def visit_if_statement(self, node: IfStatement) -> Any: pass
    
    @abstractmethod
    def visit_for_statement(self, node: ForStatement) -> Any: pass
    
    @abstractmethod
    def visit_while_statement(self, node: WhileStatement) -> Any: pass
    
    @abstractmethod
    def visit_function_call_statement(self, node: FunctionCallStatement) -> Any: pass
    
    @abstractmethod
    def visit_break(self, node: BreakStatement) -> Any: pass
    
    @abstractmethod
    def visit_continue(self, node: ContinueStatement) -> Any: pass
    
    @abstractmethod
    def visit_literal(self, node: Literal) -> Any: pass
    
    @abstractmethod
    def visit_variable(self, node: Variable) -> Any: pass
    
    @abstractmethod
    def visit_binary_op(self, node: BinaryOp) -> Any: pass
    
    @abstractmethod
    def visit_unary_op(self, node: UnaryOp) -> Any: pass
    
    @abstractmethod
    def visit_function_call(self, node: FunctionCall) -> Any: pass


# ============================================================================
# Parser (Simplified for Phase 4)
# ============================================================================

class TTCN3Parser:
    """Parses TTCN3 source code into AST"""
    
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
    
    def parse(self) -> Program:
        """Parse entire program"""
        # Simplified: just collect test cases
        module_name = "default"
        test_cases = []
        functions = []
        types = {}
        
        while not self._is_at_end():
            if self._match(TokenType.TEST):
                test_cases.append(self._parse_test_case())
            elif self._match(TokenType.FUNCTION):
                functions.append(self._parse_function())
            else:
                self._advance()
        
        return Program(module_name, [], test_cases, functions, types)
    
    def _parse_test_case(self) -> TestCaseDef:
        """Parse test case"""
        name = self._consume(TokenType.IDENTIFIER, "Expected test name").value
        self._consume(TokenType.LPAREN, "Expected '('")
        # Parse parameters (simplified - empty for now)
        self._consume(TokenType.RPAREN, "Expected ')'")
        body = self._parse_block()
        
        return TestCaseDef(name, [], body)
    
    def _parse_function(self) -> FunctionDef:
        """Parse function definition"""
        name = self._consume(TokenType.IDENTIFIER, "Expected function name").value
        self._consume(TokenType.LPAREN, "Expected '('")
        # Parse parameters (simplified - empty for now)
        self._consume(TokenType.RPAREN, "Expected ')'")
        self._consume(TokenType.RETURNS, "Expected 'returns'")
        return_type = self._parse_type()
        body = self._parse_block()
        
        return FunctionDef(name, [], return_type, body)
    
    def _parse_block(self) -> Block:
        """Parse code block"""
        self._consume(TokenType.LBRACE, "Expected '{'")
        statements = []
        
        while not self._check(TokenType.RBRACE) and not self._is_at_end():
            statements.append(self._parse_statement())
        
        self._consume(TokenType.RBRACE, "Expected '}'")
        return Block(statements)
    
    def _parse_statement(self) -> Statement:
        """Parse a statement"""
        if self._match(TokenType.VAR):
            return self._parse_var_declaration()
        elif self._match(TokenType.IF):
            return self._parse_if_statement()
        elif self._match(TokenType.FOR):
            return self._parse_for_statement()
        elif self._match(TokenType.WHILE):
            return self._parse_while_statement()
        elif self._match(TokenType.SETVERDICT):
            return self._parse_setverdict()
        elif self._match(TokenType.BREAK):
            self._consume(TokenType.SEMICOLON, "Expected ';'")
            return BreakStatement()
        elif self._match(TokenType.CONTINUE):
            self._consume(TokenType.SEMICOLON, "Expected ';'")
            return ContinueStatement()
        else:
            # Try assignment or function call
            return self._parse_expression_statement()
    
    def _parse_var_declaration(self) -> VarDeclaration:
        """Parse variable declaration"""
        var_type = self._parse_type()
        name = self._consume(TokenType.IDENTIFIER, "Expected variable name").value
        
        initial_value = None
        if self._match(TokenType.ASSIGN):
            initial_value = self._parse_expression()
        
        self._consume(TokenType.SEMICOLON, "Expected ';'")
        return VarDeclaration(name, var_type, initial_value)
    
    def _parse_if_statement(self) -> IfStatement:
        """Parse if statement"""
        self._consume(TokenType.LPAREN, "Expected '('")
        condition = self._parse_expression()
        self._consume(TokenType.RPAREN, "Expected ')'")
        
        then_block = self._parse_block()
        else_block = None
        
        if self._match(TokenType.ELSE):
            else_block = self._parse_block()
        
        return IfStatement(condition, then_block, else_block)
    
    def _parse_for_statement(self) -> ForStatement:
        """Parse for loop"""
        self._consume(TokenType.LPAREN, "Expected '('")
        var_name = self._consume(TokenType.IDENTIFIER, "Expected variable name").value
        self._consume(TokenType.ASSIGN, "Expected ':='")
        start = self._parse_expression()
        self._consume(TokenType.TO, "Expected 'to'")
        end = self._parse_expression()
        self._consume(TokenType.RPAREN, "Expected ')'")
        
        body = self._parse_block()
        return ForStatement(var_name, start, end, body)
    
    def _parse_while_statement(self) -> WhileStatement:
        """Parse while loop"""
        self._consume(TokenType.LPAREN, "Expected '('")
        condition = self._parse_expression()
        self._consume(TokenType.RPAREN, "Expected ')'")
        body = self._parse_block()
        
        return WhileStatement(condition, body)
    
    def _parse_setverdict(self) -> SetVerdictStatement:
        """Parse setverdict"""
        self._consume(TokenType.LPAREN, "Expected '('")
        verdict = self._parse_expression()
        reason = None
        # Optional reason (simplified)
        self._consume(TokenType.RPAREN, "Expected ')'")
        self._consume(TokenType.SEMICOLON, "Expected ';'")
        
        return SetVerdictStatement(verdict)
    
    def _parse_expression_statement(self) -> Statement:
        """Parse expression or assignment"""
        expr = self._parse_expression()
        self._consume(TokenType.SEMICOLON, "Expected ';'")
        
        if isinstance(expr, FunctionCall):
            return FunctionCallStatement(expr)
        else:
            # Assume assignment (simplified)
            return Assignment("dummy", expr)
    
    def _parse_expression(self) -> Expression:
        """Parse expression (simplified)"""
        return self._parse_or_expression()
    
    def _parse_or_expression(self) -> Expression:
        """Parse OR expression"""
        left = self._parse_and_expression()
        
        while self._match(TokenType.OR):
            operator = "or"
            right = self._parse_and_expression()
            left = BinaryOp(left, operator, right)
        
        return left
    
    def _parse_and_expression(self) -> Expression:
        """Parse AND expression"""
        left = self._parse_equality_expression()
        
        while self._match(TokenType.AND):
            operator = "and"
            right = self._parse_equality_expression()
            left = BinaryOp(left, operator, right)
        
        return left
    
    def _parse_equality_expression(self) -> Expression:
        """Parse equality expression"""
        left = self._parse_relational_expression()
        
        while self._check(TokenType.EQ) or self._check(TokenType.NEQ):
            token = self._advance()
            operator = token.value
            right = self._parse_relational_expression()
            left = BinaryOp(left, operator, right)
        
        return left
    
    def _parse_relational_expression(self) -> Expression:
        """Parse relational expression"""
        left = self._parse_additive_expression()
        
        while self._check(TokenType.LT) or self._check(TokenType.GT) or \
              self._check(TokenType.LTE) or self._check(TokenType.GTE):
            token = self._advance()
            operator = token.value
            right = self._parse_additive_expression()
            left = BinaryOp(left, operator, right)
        
        return left
    
    def _parse_additive_expression(self) -> Expression:
        """Parse addition/subtraction"""
        left = self._parse_multiplicative_expression()
        
        while self._check(TokenType.PLUS) or self._check(TokenType.MINUS):
            token = self._advance()
            operator = token.value
            right = self._parse_multiplicative_expression()
            left = BinaryOp(left, operator, right)
        
        return left
    
    def _parse_multiplicative_expression(self) -> Expression:
        """Parse multiplication/division"""
        left = self._parse_unary_expression()
        
        while self._check(TokenType.MULT) or self._check(TokenType.DIV) or \
              self._check(TokenType.MOD):
            token = self._advance()
            operator = token.value
            right = self._parse_unary_expression()
            left = BinaryOp(left, operator, right)
        
        return left
    
    def _parse_unary_expression(self) -> Expression:
        """Parse unary expression"""
        if self._match(TokenType.NOT):
            operator = "not"
            operand = self._parse_unary_expression()
            return UnaryOp(operator, operand)
        elif self._match(TokenType.MINUS):
            operator = "-"
            operand = self._parse_unary_expression()
            return UnaryOp(operator, operand)
        
        return self._parse_primary_expression()
    
    def _parse_primary_expression(self) -> Expression:
        """Parse primary expression"""
        # Literals
        if self._check(TokenType.NUMBER):
            token = self._advance()
            return Literal(token.value, IntType())
        
        if self._check(TokenType.STRING_LITERAL):
            token = self._advance()
            return Literal(token.value, StringType())
        
        if self._match(TokenType.TRUE):
            return Literal(True, BoolType())
        
        if self._match(TokenType.FALSE):
            return Literal(False, BoolType())
        
        # Verdicts
        if self._match(TokenType.PASS):
            return Literal(VerdictValue.PASS, VoidType())
        
        if self._match(TokenType.FAIL):
            return Literal(VerdictValue.FAIL, VoidType())
        
        if self._match(TokenType.INCONC):
            return Literal(VerdictValue.INCONC, VoidType())
        
        if self._match(TokenType.ERROR):
            return Literal(VerdictValue.ERROR, VoidType())
        
        # Parenthesized expression
        if self._match(TokenType.LPAREN):
            expr = self._parse_expression()
            self._consume(TokenType.RPAREN, "Expected ')'")
            return expr
        
        # Identifier (variable or function call)
        if self._check(TokenType.IDENTIFIER):
            name_token = self._advance()
            
            if self._check(TokenType.LPAREN):
                # Function call
                self._advance()
                args = []
                
                if not self._check(TokenType.RPAREN):
                    args.append(self._parse_expression())
                    while self._match(TokenType.COMMA):
                        args.append(self._parse_expression())
                
                self._consume(TokenType.RPAREN, "Expected ')'")
                return FunctionCall(name_token.value, args)
            else:
                # Variable
                return Variable(name_token.value)
        
        raise SyntaxError(f"Unexpected token: {self._peek()}")
    
    def _parse_type(self) -> TTCNType:
        """Parse type"""
        if self._match(TokenType.INT):
            return IntType()
        elif self._match(TokenType.BOOL):
            return BoolType()
        elif self._match(TokenType.STRING):
            return StringType()
        else:
            raise SyntaxError("Expected type")
    
    def _match(self, *types: TokenType) -> bool:
        """Check if current token matches any type"""
        for token_type in types:
            if self._check(token_type):
                self._advance()
                return True
        return False
    
    def _check(self, token_type: TokenType) -> bool:
        """Check if current token is of type"""
        if self._is_at_end():
            return False
        return self._peek().type == token_type
    
    def _advance(self) -> Token:
        """Consume current token"""
        if not self._is_at_end():
            self.pos += 1
        return self._previous()
    
    def _is_at_end(self) -> bool:
        """Check if at end of tokens"""
        return self._peek().type == TokenType.EOF
    
    def _peek(self) -> Token:
        """Get current token"""
        return self.tokens[self.pos]
    
    def _previous(self) -> Token:
        """Get previous token"""
        return self.tokens[self.pos - 1]
    
    def _consume(self, token_type: TokenType, message: str) -> Token:
        """Consume expected token"""
        if self._check(token_type):
            return self._advance()
        raise SyntaxError(f"{message} at {self._peek()}")
