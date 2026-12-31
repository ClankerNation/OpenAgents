// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";
import "../contracts/token/AgentToken.sol";

contract AgentTokenTest is Test {
    AgentToken public token;
    address public owner;
    address public user1;
    address public user2;

    uint256 public constant INITIAL_SUPPLY = 1_000_000 * 10**18;
    uint256 public constant MAX_SUPPLY = 1_000_000_000 * 10**18;

    event Transfer(address indexed from, address indexed to, uint256 value);

    function setUp() public {
        owner = address(this);
        user1 = address(0x1);
        user2 = address(0x2);

        token = new AgentToken("AgentToken", "AGENT", INITIAL_SUPPLY);
    }

    function testInitialState() public {
        assertEq(token.owner(), owner);
        assertEq(token.totalSupply(), INITIAL_SUPPLY);
        assertEq(token.balanceOf(owner), INITIAL_SUPPLY);
        assertEq(token.MAX_SUPPLY(), MAX_SUPPLY);
    }

    function testOwnerMint() public {
        uint256 mintAmount = 500 * 10**18;
        token.mint(user1, mintAmount);
        assertEq(token.balanceOf(user1), mintAmount);
        assertEq(token.totalSupply(), INITIAL_SUPPLY + mintAmount);
    }

    function testNonOwnerMintReverts() public {
        uint256 mintAmount = 500 * 10**18;
        vm.prank(user1);
        vm.expectRevert("AgentToken: caller is not the owner");
        token.mint(user1, mintAmount);
    }

    function testMaxSupplyCapReverts() public {
        // Try to mint more than MAX_SUPPLY - INITIAL_SUPPLY
        uint256 excessiveAmount = MAX_SUPPLY - INITIAL_SUPPLY + 1;
        vm.expectRevert("AgentToken: max supply exceeded");
        token.mint(user1, excessiveAmount);
    }

    function testBurnWorks() public {
        uint256 burnAmount = 100_000 * 10**18;
        uint256 initialBalance = token.balanceOf(owner);
        uint256 initialTotalSupply = token.totalSupply();

        token.burn(burnAmount);

        assertEq(token.balanceOf(owner), initialBalance - burnAmount);
        assertEq(token.totalSupply(), initialTotalSupply - burnAmount);
    }

    function testPermitExpiredReverts() public {
        uint256 deadline = block.timestamp - 1;
        uint256 nonce = token.nonces(owner);
        uint256 value = 100 * 10**18;

        bytes32 structHash = keccak256(
            abi.encode(
                token.PERMIT_TYPEHASH(),
                owner,
                user1,
                value,
                nonce,
                deadline
            )
        );

        bytes32 digest = keccak256(
            abi.encodePacked("\x19\x01", token.DOMAIN_SEPARATOR(), structHash)
        );

        (uint8 v, bytes32 r, bytes32 s) = vm.sign(1, digest);

        vm.expectRevert("AgentToken: permit expired");
        token.permit(owner, user1, value, deadline, v, r, s);
    }
}
