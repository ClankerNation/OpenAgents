// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "forge-std/Test.sol";
import "../contracts/lottery/PrizeSplit.sol";

contract PrizeSplitTest is Test {
    PrizeSplit public prizeSplit;
    address public admin;
    address public alice;
    address public bob;
    address public carol;

    function setUp() public {
        admin = address(0x1);
        alice = address(0x2);
        bob = address(0x3);
        carol = address(0x4);
        vm.prank(admin);
        prizeSplit = new PrizeSplit();
    }

    function testZeroWinnersRevert() public {
        vm.prank(admin);
        prizeSplit.fundRound{value: 1 ether}();
        address[] memory emptyWinners = new address[](0);
        vm.prank(admin);
        vm.expectRevert(bytes("No winners"));
        prizeSplit.finalizeRound(1, emptyWinners);
    }

    function testDustDistribution() public {
        vm.prank(admin);
        prizeSplit.fundRound{value: 1 ether}(); // 1e18 wei
        address[] memory winners = new address[](2);
        winners[0] = alice;
        winners[1] = bob;
        vm.prank(admin);
        prizeSplit.finalizeRound(1, winners);
        // each gets 0.5 ether, no dust
        vm.prank(alice);
        prizeSplit.claimPrize(1);
        vm.prank(bob);
        prizeSplit.claimPrize(1);
        assertEq(address(alice).balance, 0.5 ether);
        assertEq(address(bob).balance, 0.5 ether);
    }

    function testDustGoesToLastWinner() public {
        vm.prank(admin);
        prizeSplit.fundRound{value: 1 ether}();
        address[] memory winners = new address[](3);
        winners[0] = alice;
        winners[1] = bob;
        winners[2] = carol; // last winner
        vm.prank(admin);
        prizeSplit.finalizeRound(1, winners);
        // 1 ether / 3 = 0 wei remainder 1 ether (since integer division) -> dust = 1 ether
        // each share = 0 wei, dust = 1 ether, all goes to carol
        vm.prank(carol);
        prizeSplit.claimPrize(1);
        assertEq(address(carol).balance, 1 ether);
    }

    function testReentrancyProtection() public {
        // Deploy a malicious contract that tries to re‑enter claimPrize
        MaliciousReenterer attacker = new MaliciousReenterer(address(prizeSplit));
        vm.prank(admin);
        prizeSplit.fundRound{value: 1 ether}();
        address[] memory winners = new address[](1);
        winners[0] = address(attacker);
        vm.prank(admin);
        prizeSplit.finalizeRound(1, winners);
        vm.expectRevert(); // nonReentrant should revert on second call
        attacker.attack(1);
    }
}

contract MaliciousReenterer {
    PrizeSplit public target;
    constructor(address _target) {
        target = PrizeSplit(_target);
    }
    function attack(uint256 roundId) external {
        target.claimPrize(roundId);
    }
    // fallback to attempt re‑enter
    fallback() external payable {
        // try to call again – should revert due to nonReentrant
        target.claimPrize(1);
    }
}
